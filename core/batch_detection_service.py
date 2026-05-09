# -*- coding: utf-8 -*-
"""
批处理检测服务
集成批处理器和检测模块，提供高性能的批量检测服务
"""

from typing import List, Optional, Dict, Callable, Any
import numpy as np
import threading
import time
from concurrent.futures import ThreadPoolExecutor, Future
from dataclasses import dataclass

from core.detection import DetectionModule
from core.detection_result import DetectionResult
from core.batch_processor import BatchProcessor, BatchResult
from core.architecture.event_bus import Event, get_global_event_bus
from utils.log_manager import LogManager


@dataclass
class DetectionRequest:
    """检测请求数据结构"""
    frame: np.ndarray
    frame_id: int
    callback: Optional[Callable[[int, List[DetectionResult]], None]] = None
    metadata: Optional[dict] = None
    timestamp: float = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()


@dataclass
class DetectionResponse:
    """检测响应数据结构"""
    frame_id: int
    results: List[DetectionResult]
    processing_time: float
    timestamp: float
    error: Optional[str] = None


class BatchDetectionService:
    """
    批处理检测服务
    
    提供高性能的批量检测服务，自动管理批处理和结果分发
    """
    
    def __init__(self, 
                 detection_module: DetectionModule,
                 batch_size: int = 4,
                 max_batch_size: int = 16,
                 max_wait_time: float = 0.1,
                 max_memory_mb: int = 500,
                 max_workers: int = 2):
        """
        初始化批处理检测服务
        
        Args:
            detection_module: 检测模块实例
            batch_size: 初始批处理大小
            max_batch_size: 最大批处理大小
            max_wait_time: 最大等待时间
            max_memory_mb: 最大内存使用量
            max_workers: 最大工作线程数
        """
        self.detection_module = detection_module
        self.max_workers = max_workers
        
        # 初始化批处理器
        self.batch_processor = BatchProcessor(
            initial_batch_size=batch_size,
            max_batch_size=max_batch_size,
            max_wait_time=max_wait_time,
            max_memory_mb=max_memory_mb
        )
        
        # 线程池和同步
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="BatchDetection")
        self._processing_thread: Optional[threading.Thread] = None
        self._shutdown_event = threading.Event()
        self._running = False
        
        # 结果管理
        self._pending_requests: Dict[int, DetectionRequest] = {}
        self._results_lock = threading.RLock()
        
        # 性能统计
        self._stats = {
            'total_requests': 0,
            'total_batches': 0,
            'total_processing_time': 0.0,
            'average_batch_size': 0.0,
            'average_throughput_fps': 0.0
        }
        self._stats_lock = threading.Lock()
        
        # 日志和事件
        self.logger = LogManager.setup_logger('BatchDetectionService', 'logs/batch_detection.log')
        self.event_bus = get_global_event_bus()
        
        self.logger.info(f"批处理检测服务初始化完成 - 批大小: {batch_size}, "
                        f"最大工作线程: {max_workers}")
    
    def start(self) -> None:
        """启动批处理检测服务"""
        if self._running:
            self.logger.warning("批处理检测服务已在运行")
            return
        
        self._running = True
        self._shutdown_event.clear()
        
        # 启动处理线程
        self._processing_thread = threading.Thread(
            target=self._processing_loop,
            name="BatchDetectionProcessing",
            daemon=True
        )
        self._processing_thread.start()
        
        self.logger.info("批处理检测服务已启动")
        
        # 发布服务启动事件
        self.event_bus.publish(Event(
            type="batch_detection_service_started",
            data={
                "batch_size": self.batch_processor.get_current_batch_size(),
                "max_workers": self.max_workers
            },
            source="BatchDetectionService"
        ))
    
    def stop(self) -> None:
        """停止批处理检测服务"""
        if not self._running:
            return
        
        self.logger.info("正在停止批处理检测服务...")
        
        # 设置停止标志
        self._running = False
        self._shutdown_event.set()
        
        # 停止批处理器
        self.batch_processor.shutdown()
        
        # 等待处理线程结束
        if self._processing_thread and self._processing_thread.is_alive():
            self._processing_thread.join(timeout=5.0)
        
        # 关闭线程池
        self._executor.shutdown(wait=True)
        
        # 清理待处理请求
        with self._results_lock:
            pending_count = len(self._pending_requests)
            self._pending_requests.clear()
        
        self.logger.info(f"批处理检测服务已停止，清理了 {pending_count} 个待处理请求")
        
        # 发布服务停止事件
        self.event_bus.publish(Event(
            type="batch_detection_service_stopped",
            data={"pending_requests_cleared": pending_count},
            source="BatchDetectionService"
        ))
    
    def detect_async(self, frame: np.ndarray, frame_id: int, 
                    callback: Optional[Callable[[int, List[DetectionResult]], None]] = None,
                    metadata: Optional[dict] = None) -> Future[DetectionResponse]:
        """
        异步检测请求
        
        Args:
            frame: 输入帧
            frame_id: 帧ID
            callback: 结果回调函数
            metadata: 可选元数据
            
        Returns:
            Future[DetectionResponse]: 检测结果的Future对象
        """
        if not self._running:
            raise RuntimeError("批处理检测服务未运行")
        
        # 创建检测请求
        request = DetectionRequest(
            frame=frame,
            frame_id=frame_id,
            callback=callback,
            metadata=metadata
        )
        
        # 创建Future对象
        future = Future()
        
        # 存储请求
        with self._results_lock:
            self._pending_requests[frame_id] = request
        
        # 添加到批处理队列
        self.batch_processor.add_frame(frame, frame_id, {
            'future': future,
            'request': request
        })
        
        # 更新统计
        with self._stats_lock:
            self._stats['total_requests'] += 1
        
        return future
    
    def detect_sync(self, frame: np.ndarray, frame_id: int, 
                   timeout: float = 5.0) -> DetectionResponse:
        """
        同步检测请求
        
        Args:
            frame: 输入帧
            frame_id: 帧ID
            timeout: 超时时间
            
        Returns:
            DetectionResponse: 检测结果
        """
        future = self.detect_async(frame, frame_id)
        
        try:
            return future.result(timeout=timeout)
        except Exception as e:
            return DetectionResponse(
                frame_id=frame_id,
                results=[],
                processing_time=0.0,
                timestamp=time.time(),
                error=str(e)
            )
    
    def get_queue_size(self) -> int:
        """获取当前队列大小"""
        return self.batch_processor.get_queue_size()
    
    def get_current_batch_size(self) -> int:
        """获取当前批处理大小"""
        return self.batch_processor.get_current_batch_size()
    
    def set_batch_size(self, new_size: int) -> None:
        """设置批处理大小"""
        self.batch_processor.set_batch_size(new_size)
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计信息"""
        with self._stats_lock:
            stats = self._stats.copy()
        
        # 添加批处理器统计
        batch_metrics = self.batch_processor.get_performance_metrics()
        if batch_metrics:
            recent_metrics = batch_metrics[-10:]  # 最近10个批次
            stats.update({
                'recent_avg_throughput_fps': sum(m.throughput_fps for m in recent_metrics) / len(recent_metrics),
                'recent_avg_memory_mb': sum(m.memory_usage_mb for m in recent_metrics) / len(recent_metrics),
                'recent_avg_batch_size': sum(m.batch_size for m in recent_metrics) / len(recent_metrics)
            })
        
        stats.update({
            'queue_size': self.get_queue_size(),
            'current_batch_size': self.get_current_batch_size(),
            'pending_requests': len(self._pending_requests),
            'is_running': self._running
        })
        
        return stats
    
    def _processing_loop(self) -> None:
        """批处理主循环"""
        self.logger.info("批处理检测循环已启动")
        
        while self._running and not self._shutdown_event.is_set():
            try:
                # 处理一个批次
                batch_results = self.batch_processor.process_batch(self._batch_detection_func)
                
                if batch_results:
                    # 分发结果
                    self._distribute_results(batch_results)
                    
                    # 更新统计
                    with self._stats_lock:
                        self._stats['total_batches'] += 1
                        self._stats['total_processing_time'] += sum(r.processing_time for r in batch_results)
                        
                        if self._stats['total_batches'] > 0:
                            self._stats['average_batch_size'] = (
                                self._stats['total_requests'] / self._stats['total_batches']
                            )
                            
                            if self._stats['total_processing_time'] > 0:
                                self._stats['average_throughput_fps'] = (
                                    self._stats['total_requests'] / self._stats['total_processing_time']
                                )
                
                # 短暂休眠避免CPU占用过高
                time.sleep(0.001)
                
            except Exception as e:
                self.logger.error(f"批处理循环出错: {str(e)}")
                time.sleep(0.1)  # 出错时稍长休眠
        
        self.logger.info("批处理检测循环已结束")
    
    def _batch_detection_func(self, frames: List[np.ndarray]) -> List[List[DetectionResult]]:
        """
        批量检测函数
        
        Args:
            frames: 帧列表
            
        Returns:
            List[List[DetectionResult]]: 检测结果列表
        """
        try:
            return self.detection_module.detect_batch(frames)
        except Exception as e:
            self.logger.error(f"批量检测失败: {str(e)}")
            # 返回空结果列表
            return [[] for _ in frames]
    
    def _distribute_results(self, batch_results: List[BatchResult]) -> None:
        """
        分发批处理结果
        
        Args:
            batch_results: 批处理结果列表
        """
        for batch_result in batch_results:
            frame_id = batch_result.frame_id
            detection_results = batch_result.result or []
            
            try:
                # 获取对应的请求
                with self._results_lock:
                    request = self._pending_requests.pop(frame_id, None)
                
                if request is None:
                    self.logger.warning(f"未找到帧ID {frame_id} 对应的请求")
                    continue
                
                # 创建响应
                response = DetectionResponse(
                    frame_id=frame_id,
                    results=detection_results,
                    processing_time=batch_result.processing_time,
                    timestamp=batch_result.timestamp
                )
                
                # 获取Future对象
                metadata = batch_result.metadata or {}
                future = metadata.get('future')
                if future and not future.done():
                    future.set_result(response)
                
                # 调用回调函数
                if request.callback:
                    try:
                        request.callback(frame_id, detection_results)
                    except Exception as e:
                        self.logger.error(f"回调函数执行失败: {str(e)}")
                
                # 发布结果事件
                self.event_bus.publish(Event(
                    type="detection_result",
                    data={
                        "frame_id": frame_id,
                        "detection_count": len(detection_results),
                        "processing_time": batch_result.processing_time
                    },
                    source="BatchDetectionService"
                ))
                
            except Exception as e:
                self.logger.error(f"分发结果失败 (frame_id: {frame_id}): {str(e)}")
                
                # 设置Future错误
                metadata = batch_result.metadata or {}
                future = metadata.get('future')
                if future and not future.done():
                    future.set_exception(e)
    
    def __enter__(self):
        """上下文管理器入口"""
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.stop()