# -*- coding: utf-8 -*-
"""
批处理器核心组件
实现自适应批处理大小、内存监控和帧队列管理
"""

from typing import List, Optional, Tuple, Callable, Any
import numpy as np
from collections import deque
import threading
import time
import psutil
from dataclasses import dataclass
from enum import Enum

from utils.log_manager import LogManager
from core.architecture.event_bus import Event, get_global_event_bus


class BatchTriggerReason(Enum):
    """批处理触发原因"""
    SIZE_THRESHOLD = "size_threshold"
    TIME_THRESHOLD = "time_threshold"
    MEMORY_PRESSURE = "memory_pressure"
    MANUAL_TRIGGER = "manual_trigger"


@dataclass
class BatchFrame:
    """批处理帧数据结构"""
    frame: np.ndarray
    frame_id: int
    timestamp: float
    metadata: Optional[dict] = None


@dataclass
class BatchResult:
    """批处理结果数据结构"""
    frame_id: int
    result: Any
    processing_time: float
    timestamp: float
    metadata: Optional[dict] = None


@dataclass
class BatchMetrics:
    """批处理性能指标"""
    batch_size: int
    processing_time: float
    throughput_fps: float
    memory_usage_mb: float
    trigger_reason: BatchTriggerReason
    timestamp: float


class BatchProcessor:
    """
    批处理器 - 优化CPU利用率和推理性能
    
    支持自适应批处理大小、内存监控和自动调整机制
    """
    
    def __init__(self, 
                 initial_batch_size: int = 4,
                 max_batch_size: int = 16,
                 min_batch_size: int = 1,
                 max_wait_time: float = 0.1,
                 max_memory_mb: int = 500,
                 memory_check_interval: int = 10):
        """
        初始化批处理器
        
        Args:
            initial_batch_size: 初始批处理大小
            max_batch_size: 最大批处理大小
            min_batch_size: 最小批处理大小
            max_wait_time: 最大等待时间（秒）
            max_memory_mb: 最大内存使用量（MB）
            memory_check_interval: 内存检查间隔（帧数）
        """
        # 批处理配置
        self.batch_size = initial_batch_size
        self.max_batch_size = max_batch_size
        self.min_batch_size = min_batch_size
        self.max_wait_time = max_wait_time
        self.max_memory_mb = max_memory_mb
        self.memory_check_interval = memory_check_interval
        
        # 帧队列和结果队列
        self._frame_queue: deque[BatchFrame] = deque()
        self._result_queue: deque[BatchResult] = deque()
        
        # 线程同步
        self._processing_lock = threading.RLock()
        self._batch_ready = threading.Event()
        self._shutdown_event = threading.Event()
        
        # 性能监控
        self._performance_history: deque[BatchMetrics] = deque(maxlen=100)
        self._frame_count = 0
        self._last_memory_check = 0
        self._last_batch_time = 0
        
        # 自适应调整参数
        self._performance_window = 20  # 性能评估窗口大小
        self._adjustment_cooldown = 5.0  # 调整冷却时间（秒）
        self._last_adjustment_time = 0
        
        # 日志和事件
        self.logger = LogManager.setup_logger('BatchProcessor', 'logs/batch_processor.log')
        self.event_bus = get_global_event_bus()
        
        self.logger.info(f"批处理器初始化完成 - 初始批大小: {initial_batch_size}, "
                        f"内存限制: {max_memory_mb}MB, 最大等待时间: {max_wait_time}s")
    
    def add_frame(self, frame: np.ndarray, frame_id: int, metadata: Optional[dict] = None) -> None:
        """
        添加帧到批处理队列
        
        Args:
            frame: 输入帧
            frame_id: 帧ID
            metadata: 可选的元数据
        """
        if self._shutdown_event.is_set():
            return
        
        current_time = time.time()
        batch_frame = BatchFrame(
            frame=frame,
            frame_id=frame_id,
            timestamp=current_time,
            metadata=metadata
        )
        
        with self._processing_lock:
            # 检查内存使用
            self._frame_count += 1
            if self._frame_count % self.memory_check_interval == 0:
                self._check_memory_pressure()
            
            # 添加到队列
            self._frame_queue.append(batch_frame)
            
            # 检查是否需要处理批次
            should_process, reason = self._should_process_batch()
            if should_process:
                self._batch_ready.set()
                
                # 发布批处理触发事件
                self.event_bus.publish(Event(
                    type="batch_trigger",
                    data={
                        "reason": reason.value,
                        "queue_size": len(self._frame_queue),
                        "batch_size": self.batch_size
                    },
                    source="BatchProcessor"
                ))
    
    def process_batch(self, processor_func: Callable[[List[np.ndarray]], List[Any]]) -> List[BatchResult]:
        """
        处理一个批次的帧
        
        Args:
            processor_func: 批处理函数，接收帧列表，返回结果列表
            
        Returns:
            List[BatchResult]: 批处理结果列表
        """
        if self._shutdown_event.is_set():
            return []
        
        batch_frames = []
        trigger_reason = BatchTriggerReason.MANUAL_TRIGGER
        
        with self._processing_lock:
            # 检查是否有帧需要处理
            if not self._frame_queue:
                # 等待批次准备就绪
                if not self._batch_ready.wait(timeout=self.max_wait_time):
                    return []
            
            # 再次检查队列（可能在等待期间有帧添加）
            if not self._frame_queue:
                self._batch_ready.clear()
                return []
            
            # 检查是否应该处理批次
            should_process, trigger_reason = self._should_process_batch()
            
            if should_process or len(self._frame_queue) > 0:
                # 提取批次数据
                current_batch_size = min(len(self._frame_queue), self.batch_size)
                
                for _ in range(current_batch_size):
                    if self._frame_queue:
                        batch_frames.append(self._frame_queue.popleft())
            
            self._batch_ready.clear()
        
        if not batch_frames:
            return []
        
        # 执行批处理
        start_time = time.time()
        frames = [bf.frame for bf in batch_frames]
        
        try:
            # 调用处理函数
            batch_results = processor_func(frames)
            
            # 确保结果数量匹配
            if len(batch_results) != len(batch_frames):
                self.logger.warning(f"批处理结果数量不匹配: 期望{len(batch_frames)}, 实际{len(batch_results)}")
                # 填充缺失的结果
                while len(batch_results) < len(batch_frames):
                    batch_results.append(None)
            
            processing_time = time.time() - start_time
            
            # 创建结果对象
            results = []
            for i, (batch_frame, result) in enumerate(zip(batch_frames, batch_results)):
                batch_result = BatchResult(
                    frame_id=batch_frame.frame_id,
                    result=result,
                    processing_time=processing_time / len(batch_frames),  # 平均处理时间
                    timestamp=time.time()
                )
                # 传递元数据
                if batch_frame.metadata:
                    batch_result.metadata = batch_frame.metadata
                results.append(batch_result)
            
            # 记录性能指标
            self._record_performance_metrics(
                batch_size=len(batch_frames),
                processing_time=processing_time,
                trigger_reason=trigger_reason
            )
            
            # 自适应调整批处理大小
            self._adaptive_batch_size_adjustment()
            
            return results
            
        except Exception as e:
            self.logger.error(f"批处理执行失败: {str(e)}")
            
            # 发布错误事件
            self.event_bus.publish(Event(
                type="batch_processing_error",
                data={
                    "error": str(e),
                    "batch_size": len(batch_frames),
                    "frame_ids": [bf.frame_id for bf in batch_frames]
                },
                source="BatchProcessor"
            ))
            
            return []
    
    def get_queue_size(self) -> int:
        """获取当前队列大小"""
        with self._processing_lock:
            return len(self._frame_queue)
    
    def get_current_batch_size(self) -> int:
        """获取当前批处理大小"""
        return self.batch_size
    
    def set_batch_size(self, new_size: int) -> None:
        """手动设置批处理大小"""
        if self.min_batch_size <= new_size <= self.max_batch_size:
            old_size = self.batch_size
            self.batch_size = new_size
            self.logger.info(f"批处理大小已调整: {old_size} -> {new_size}")
            
            # 发布批大小变化事件
            self.event_bus.publish(Event(
                type="batch_size_changed",
                data={
                    "old_size": old_size,
                    "new_size": new_size,
                    "reason": "manual"
                },
                source="BatchProcessor"
            ))
        else:
            self.logger.warning(f"无效的批处理大小: {new_size}, 有效范围: [{self.min_batch_size}, {self.max_batch_size}]")
    
    def get_performance_metrics(self) -> List[BatchMetrics]:
        """获取性能指标历史"""
        return list(self._performance_history)
    
    def get_current_performance(self) -> Optional[BatchMetrics]:
        """获取当前性能指标"""
        if self._performance_history:
            return self._performance_history[-1]
        return None
    
    def clear_queue(self) -> int:
        """清空队列并返回清空的帧数"""
        with self._processing_lock:
            cleared_count = len(self._frame_queue)
            self._frame_queue.clear()
            self._batch_ready.clear()
            
            if cleared_count > 0:
                self.logger.info(f"队列已清空，丢弃 {cleared_count} 帧")
            
            return cleared_count
    
    def shutdown(self) -> None:
        """关闭批处理器"""
        self._shutdown_event.set()
        self._batch_ready.set()  # 唤醒等待的线程
        
        # 清空队列
        cleared_count = self.clear_queue()
        
        self.logger.info(f"批处理器已关闭，清理了 {cleared_count} 个待处理帧")
    
    def _should_process_batch(self) -> Tuple[bool, BatchTriggerReason]:
        """
        判断是否应该处理批次
        
        Returns:
            Tuple[bool, BatchTriggerReason]: (是否处理, 触发原因)
        """
        if not self._frame_queue:
            return False, BatchTriggerReason.MANUAL_TRIGGER
        
        # 检查批大小阈值
        if len(self._frame_queue) >= self.batch_size:
            return True, BatchTriggerReason.SIZE_THRESHOLD
        
        # 检查时间阈值
        oldest_timestamp = self._frame_queue[0].timestamp
        if (time.time() - oldest_timestamp) > self.max_wait_time:
            return True, BatchTriggerReason.TIME_THRESHOLD
        
        # 检查内存压力
        if self._is_memory_pressure():
            return True, BatchTriggerReason.MEMORY_PRESSURE
        
        return False, BatchTriggerReason.MANUAL_TRIGGER
    
    def _check_memory_pressure(self) -> None:
        """检查内存压力并调整批处理大小"""
        try:
            current_memory = self._estimate_memory_usage()
            
            if current_memory > self.max_memory_mb:
                # 内存压力过大，减小批处理大小
                if self.batch_size > self.min_batch_size:
                    old_size = self.batch_size
                    self.batch_size = max(self.min_batch_size, self.batch_size - 1)
                    
                    self.logger.warning(f"内存压力过大 ({current_memory:.1f}MB > {self.max_memory_mb}MB), "
                                      f"批处理大小调整: {old_size} -> {self.batch_size}")
                    
                    # 发布内存压力事件
                    self.event_bus.publish(Event(
                        type="memory_pressure_detected",
                        data={
                            "current_memory_mb": current_memory,
                            "max_memory_mb": self.max_memory_mb,
                            "old_batch_size": old_size,
                            "new_batch_size": self.batch_size
                        },
                        source="BatchProcessor"
                    ))
                
                # 强制处理当前批次
                if self._frame_queue:
                    self._batch_ready.set()
        
        except Exception as e:
            self.logger.error(f"内存检查失败: {str(e)}")
    
    def _is_memory_pressure(self) -> bool:
        """检查是否存在内存压力"""
        try:
            current_memory = self._estimate_memory_usage()
            return current_memory > self.max_memory_mb * 0.8  # 80%阈值
        except Exception:
            return False
    
    def _estimate_memory_usage(self) -> float:
        """
        估算当前内存使用量（MB）
        
        Returns:
            float: 内存使用量（MB）
        """
        if not self._frame_queue:
            return 0.0
        
        try:
            # 估算队列中帧的内存使用
            sample_frame = self._frame_queue[0].frame
            frame_size_mb = sample_frame.nbytes / (1024 * 1024)
            queue_memory = frame_size_mb * len(self._frame_queue)
            
            # 获取进程内存使用
            process = psutil.Process()
            process_memory_mb = process.memory_info().rss / (1024 * 1024)
            
            return queue_memory + process_memory_mb * 0.1  # 估算10%的进程内存用于批处理
            
        except Exception as e:
            self.logger.warning(f"内存估算失败: {str(e)}")
            return 0.0
    
    def _record_performance_metrics(self, batch_size: int, processing_time: float, 
                                  trigger_reason: BatchTriggerReason) -> None:
        """记录性能指标"""
        try:
            # 计算吞吐量
            throughput_fps = batch_size / processing_time if processing_time > 0 else 0
            
            # 获取内存使用
            memory_usage_mb = self._estimate_memory_usage()
            
            # 创建性能指标
            metrics = BatchMetrics(
                batch_size=batch_size,
                processing_time=processing_time,
                throughput_fps=throughput_fps,
                memory_usage_mb=memory_usage_mb,
                trigger_reason=trigger_reason,
                timestamp=time.time()
            )
            
            self._performance_history.append(metrics)
            self._last_batch_time = time.time()
            
            # 发布性能指标事件
            self.event_bus.publish(Event(
                type="batch_performance_metrics",
                data={
                    "batch_size": batch_size,
                    "processing_time": processing_time,
                    "throughput_fps": throughput_fps,
                    "memory_usage_mb": memory_usage_mb,
                    "trigger_reason": trigger_reason.value
                },
                source="BatchProcessor"
            ))
            
        except Exception as e:
            self.logger.error(f"记录性能指标失败: {str(e)}")
    
    def _adaptive_batch_size_adjustment(self) -> None:
        """自适应批处理大小调整"""
        current_time = time.time()
        
        # 检查调整冷却时间
        if current_time - self._last_adjustment_time < self._adjustment_cooldown:
            return
        
        # 需要足够的性能历史数据
        if len(self._performance_history) < self._performance_window:
            return
        
        try:
            # 分析最近的性能数据
            recent_metrics = list(self._performance_history)[-self._performance_window:]
            avg_throughput = sum(m.throughput_fps for m in recent_metrics) / len(recent_metrics)
            avg_memory = sum(m.memory_usage_mb for m in recent_metrics) / len(recent_metrics)
            
            old_batch_size = self.batch_size
            adjustment_made = False
            
            # 调整策略
            if avg_throughput < 15.0 and self.batch_size > self.min_batch_size:
                # 吞吐量过低，减小批处理大小
                self.batch_size = max(self.min_batch_size, self.batch_size - 1)
                adjustment_made = True
                reason = "low_throughput"
                
            elif avg_throughput > 30.0 and avg_memory < self.max_memory_mb * 0.6 and self.batch_size < self.max_batch_size:
                # 吞吐量良好且内存充足，增加批处理大小
                self.batch_size = min(self.max_batch_size, self.batch_size + 1)
                adjustment_made = True
                reason = "high_throughput_low_memory"
                
            elif avg_memory > self.max_memory_mb * 0.8 and self.batch_size > self.min_batch_size:
                # 内存使用过高，减小批处理大小
                self.batch_size = max(self.min_batch_size, self.batch_size - 1)
                adjustment_made = True
                reason = "high_memory_usage"
            
            if adjustment_made:
                self._last_adjustment_time = current_time
                
                self.logger.info(f"自适应调整批处理大小: {old_batch_size} -> {self.batch_size} "
                               f"(原因: {reason}, 平均吞吐量: {avg_throughput:.1f}fps, "
                               f"平均内存: {avg_memory:.1f}MB)")
                
                # 发布调整事件
                self.event_bus.publish(Event(
                    type="adaptive_batch_size_adjustment",
                    data={
                        "old_size": old_batch_size,
                        "new_size": self.batch_size,
                        "reason": reason,
                        "avg_throughput_fps": avg_throughput,
                        "avg_memory_mb": avg_memory
                    },
                    source="BatchProcessor"
                ))
        
        except Exception as e:
            self.logger.error(f"自适应调整失败: {str(e)}")