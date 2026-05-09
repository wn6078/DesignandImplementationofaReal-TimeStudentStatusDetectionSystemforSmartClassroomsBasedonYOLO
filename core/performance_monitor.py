# -*- coding: utf-8 -*-
"""
性能监控器模块

提供增强的性能监控功能，包括FPS、延迟、吞吐量等指标收集，
性能警告和阈值检查机制。

需求 2.1: THE Performance_Monitor SHALL 实时收集FPS、延迟、吞吐量等性能指标
需求 2.2: 当性能指标超出阈值时，THE Performance_Monitor SHALL 发出警告通知
需求 2.5: THE Performance_Monitor SHALL 监控CPU和内存资源使用情况
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Callable, Any
import time
import threading
from collections import deque
import json
import csv
from pathlib import Path

try:
    import psutil
except ImportError:
    psutil = None

try:
    from utils.log_manager import SystemMonitorLogger
except ImportError:
    # Fallback logger
    import logging
    
    class SystemMonitorLogger:
        def __init__(self, name):
            self.logger = logging.getLogger(name)


@dataclass
class PerformanceMetrics:
    """性能指标数据结构"""
    timestamp: float
    fps: float
    cpu_usage: float
    memory_usage_mb: float
    inference_time_ms: float
    queue_size: int
    batch_size: int
    throughput_fps: float = 0.0
    detection_latency_ms: float = 0.0
    tracking_latency_ms: float = 0.0
    database_latency_ms: float = 0.0
    cache_hit_rate: float = 0.0
    active_threads: int = 0
    disk_usage_mb: float = 0.0


class PerformanceMonitor:
    """性能监控器
    
    实现需求:
    - 2.1: 实时收集FPS、延迟、吞吐量等性能指标
    - 2.2: 性能指标超出阈值时发出警告通知
    - 2.5: 监控CPU和内存资源使用情况
    """
    
    def __init__(self, history_size: int = 1000):
        """初始化性能监控器
        
        Args:
            history_size: 历史数据保存数量
        """
        self.history_size = history_size
        self._metrics_history: deque = deque(maxlen=history_size)
        self._current_metrics = PerformanceMetrics(0, 0, 0, 0, 0, 0, 0)
        
        # 性能阈值配置
        self.fps_threshold_low = 15.0
        self.fps_threshold_high = 60.0
        self.cpu_threshold_high = 80.0
        self.memory_threshold_mb = 1000.0
        self.inference_threshold_ms = 200.0
        self.latency_threshold_ms = 100.0
        
        # 监控状态
        self._monitoring = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()
        
        # 警告回调函数列表
        self._warning_callbacks: List[Callable[[str, PerformanceMetrics], None]] = []
        
        # FPS计算相关
        self._frame_timestamps: deque = deque(maxlen=30)
        self._last_fps_calculation = 0.0
        
        # 吞吐量计算
        self._processed_frames = 0
        self._throughput_start_time = time.time()
        
        # 系统进程信息
        if psutil:
            try:
                self._process = psutil.Process()
            except Exception:
                self._process = None
        else:
            self._process = None
        
        # 日志记录器
        self.logger = SystemMonitorLogger("performance_monitor")
        
        if hasattr(self.logger, 'logger'):
            self.logger.logger.info("性能监控器初始化完成")
    
    def start_monitoring(self) -> None:
        """开始性能监控"""
        with self._lock:
            if self._monitoring:
                return
            
            self._monitoring = True
            self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self._monitor_thread.start()
            
            if hasattr(self.logger, 'logger'):
                self.logger.logger.info("性能监控已启动")
    
    def stop_monitoring(self) -> None:
        """停止性能监控"""
        with self._lock:
            if not self._monitoring:
                return
            
            self._monitoring = False
            
            if self._monitor_thread and self._monitor_thread.is_alive():
                self._monitor_thread.join(timeout=1.0)
            
            if hasattr(self.logger, 'logger'):
                self.logger.logger.info("性能监控已停止")
    
    def record_frame_processing(self, 
                              inference_time: float,
                              queue_size: int,
                              batch_size: int) -> None:
        """记录帧处理性能
        
        Args:
            inference_time: 推理时间（秒）
            queue_size: 队列大小
            batch_size: 批处理大小
        """
        current_time = time.time()
        
        # 记录帧时间戳用于FPS计算
        self._frame_timestamps.append(current_time)
        self._processed_frames += batch_size
        
        # 计算FPS
        fps = self._calculate_fps()
        
        # 计算吞吐量
        throughput = self._calculate_throughput()
        
        # 获取系统资源使用
        cpu_usage, memory_usage_mb, disk_usage_mb, active_threads = self._get_system_metrics()
        
        # 创建性能指标
        metrics = PerformanceMetrics(
            timestamp=current_time,
            fps=fps,
            cpu_usage=cpu_usage,
            memory_usage_mb=memory_usage_mb,
            inference_time_ms=inference_time * 1000,
            queue_size=queue_size,
            batch_size=batch_size,
            throughput_fps=throughput,
            disk_usage_mb=disk_usage_mb,
            active_threads=active_threads
        )
        
        with self._lock:
            self._metrics_history.append(metrics)
            self._current_metrics = metrics
        
        # 检查性能警告
        self._check_performance_warnings(metrics)
        
        # 记录到日志
        self._log_metrics(metrics)
    
    def record_detection_latency(self, latency_ms: float) -> None:
        """记录检测延迟"""
        with self._lock:
            self._current_metrics.detection_latency_ms = latency_ms
    
    def record_tracking_latency(self, latency_ms: float) -> None:
        """记录跟踪延迟"""
        with self._lock:
            self._current_metrics.tracking_latency_ms = latency_ms
    
    def record_database_latency(self, latency_ms: float) -> None:
        """记录数据库延迟"""
        with self._lock:
            self._current_metrics.database_latency_ms = latency_ms
    
    def record_cache_hit_rate(self, hit_rate: float) -> None:
        """记录缓存命中率"""
        with self._lock:
            self._current_metrics.cache_hit_rate = hit_rate
    
    def get_current_metrics(self) -> PerformanceMetrics:
        """获取当前性能指标"""
        with self._lock:
            return self._current_metrics
    
    def get_metrics_history(self, duration_seconds: int = 60) -> List[PerformanceMetrics]:
        """获取指定时间段的性能历史"""
        cutoff_time = time.time() - duration_seconds
        
        with self._lock:
            return [m for m in self._metrics_history if m.timestamp >= cutoff_time]
    
    def get_performance_summary(self) -> Dict[str, float]:
        """获取性能摘要统计"""
        with self._lock:
            if not self._metrics_history:
                return {}
            
            recent_metrics = list(self._metrics_history)[-100:]  # 最近100个数据点
            
            if not recent_metrics:
                return {}
            
            return {
                'avg_fps': sum(m.fps for m in recent_metrics) / len(recent_metrics),
                'avg_cpu_usage': sum(m.cpu_usage for m in recent_metrics) / len(recent_metrics),
                'avg_memory_mb': sum(m.memory_usage_mb for m in recent_metrics) / len(recent_metrics),
                'avg_inference_ms': sum(m.inference_time_ms for m in recent_metrics) / len(recent_metrics),
                'avg_throughput_fps': sum(m.throughput_fps for m in recent_metrics) / len(recent_metrics),
                'max_fps': max(m.fps for m in recent_metrics),
                'min_fps': min(m.fps for m in recent_metrics),
                'max_memory_mb': max(m.memory_usage_mb for m in recent_metrics),
                'avg_detection_latency_ms': sum(m.detection_latency_ms for m in recent_metrics) / len(recent_metrics),
                'avg_cache_hit_rate': sum(m.cache_hit_rate for m in recent_metrics) / len(recent_metrics)
            }
    
    def add_warning_callback(self, callback: Callable[[str, PerformanceMetrics], None]) -> None:
        """添加性能警告回调函数"""
        self._warning_callbacks.append(callback)
    
    def remove_warning_callback(self, callback: Callable[[str, PerformanceMetrics], None]) -> None:
        """移除性能警告回调函数"""
        if callback in self._warning_callbacks:
            self._warning_callbacks.remove(callback)
    
    def set_thresholds(self, **thresholds) -> None:
        """设置性能阈值"""
        for key, value in thresholds.items():
            if hasattr(self, key):
                setattr(self, key, value)
                if hasattr(self.logger, 'logger'):
                    self.logger.logger.info(f"性能阈值更新: {key} = {value}")
    
    def export_metrics_to_json(self, filepath: str, duration_seconds: int = 3600) -> bool:
        """导出性能数据到JSON文件"""
        try:
            metrics_data = self.get_metrics_history(duration_seconds)
            
            # 转换为可序列化的字典列表
            export_data = []
            for metrics in metrics_data:
                export_data.append({
                    'timestamp': metrics.timestamp,
                    'fps': metrics.fps,
                    'cpu_usage': metrics.cpu_usage,
                    'memory_usage_mb': metrics.memory_usage_mb,
                    'inference_time_ms': metrics.inference_time_ms,
                    'queue_size': metrics.queue_size,
                    'batch_size': metrics.batch_size,
                    'throughput_fps': metrics.throughput_fps,
                    'detection_latency_ms': metrics.detection_latency_ms,
                    'tracking_latency_ms': metrics.tracking_latency_ms,
                    'database_latency_ms': metrics.database_latency_ms,
                    'cache_hit_rate': metrics.cache_hit_rate,
                    'active_threads': metrics.active_threads,
                    'disk_usage_mb': metrics.disk_usage_mb
                })
            
            # 写入JSON文件
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)
            
            if hasattr(self.logger, 'logger'):
                self.logger.logger.info(f"性能数据已导出到: {filepath}")
            return True
            
        except Exception as e:
            if hasattr(self.logger, 'logger'):
                self.logger.logger.error(f"导出性能数据失败: {str(e)}")
            return False
    
    def export_metrics_to_csv(self, filepath: str, duration_seconds: int = 3600) -> bool:
        """导出性能数据到CSV文件"""
        try:
            metrics_data = self.get_metrics_history(duration_seconds)
            
            if not metrics_data:
                return False
            
            # 写入CSV文件
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            with open(filepath, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                
                # 写入表头
                writer.writerow([
                    'timestamp', 'fps', 'cpu_usage', 'memory_usage_mb',
                    'inference_time_ms', 'queue_size', 'batch_size',
                    'throughput_fps', 'detection_latency_ms', 'tracking_latency_ms',
                    'database_latency_ms', 'cache_hit_rate', 'active_threads',
                    'disk_usage_mb'
                ])
                
                # 写入数据
                for metrics in metrics_data:
                    writer.writerow([
                        metrics.timestamp, metrics.fps, metrics.cpu_usage,
                        metrics.memory_usage_mb, metrics.inference_time_ms,
                        metrics.queue_size, metrics.batch_size, metrics.throughput_fps,
                        metrics.detection_latency_ms, metrics.tracking_latency_ms,
                        metrics.database_latency_ms, metrics.cache_hit_rate,
                        metrics.active_threads, metrics.disk_usage_mb
                    ])
            
            if hasattr(self.logger, 'logger'):
                self.logger.logger.info(f"性能数据已导出到: {filepath}")
            return True
            
        except Exception as e:
            if hasattr(self.logger, 'logger'):
                self.logger.logger.error(f"导出性能数据失败: {str(e)}")
            return False
    
    def _calculate_fps(self) -> float:
        """计算当前FPS"""
        if len(self._frame_timestamps) < 2:
            return 0.0
        
        # 使用最近的帧时间戳计算FPS
        recent_timestamps = list(self._frame_timestamps)[-10:]  # 最近10帧
        if len(recent_timestamps) < 2:
            return 0.0
        
        time_span = recent_timestamps[-1] - recent_timestamps[0]
        if time_span <= 0:
            return 0.0
        
        return (len(recent_timestamps) - 1) / time_span
    
    def _calculate_throughput(self) -> float:
        """计算吞吐量（帧/秒）"""
        current_time = time.time()
        elapsed_time = current_time - self._throughput_start_time
        
        if elapsed_time <= 0:
            return 0.0
        
        return self._processed_frames / elapsed_time
    
    def _get_system_metrics(self) -> tuple:
        """获取系统资源指标"""
        try:
            if self._process and psutil:
                # CPU使用率
                cpu_usage = self._process.cpu_percent()
                
                # 内存使用
                memory_info = self._process.memory_info()
                memory_usage_mb = memory_info.rss / (1024 * 1024)
                
                # 活跃线程数
                active_threads = self._process.num_threads()
                
                # 磁盘使用（简化版本，获取当前目录磁盘使用）
                try:
                    disk_usage = psutil.disk_usage('.')
                    disk_usage_mb = disk_usage.used / (1024 * 1024)
                except Exception:
                    disk_usage_mb = 0.0
                
                return cpu_usage, memory_usage_mb, disk_usage_mb, active_threads
            else:
                return 0.0, 0.0, 0.0, 0
                
        except Exception as e:
            if hasattr(self.logger, 'logger'):
                self.logger.logger.warning(f"获取系统指标失败: {str(e)}")
            return 0.0, 0.0, 0.0, 0
    
    def _check_performance_warnings(self, metrics: PerformanceMetrics) -> None:
        """检查性能警告"""
        warnings = []
        
        # 检查FPS
        if metrics.fps > 0:
            if metrics.fps < self.fps_threshold_low:
                warnings.append(f"FPS过低: {metrics.fps:.1f} < {self.fps_threshold_low}")
            elif metrics.fps > self.fps_threshold_high:
                warnings.append(f"FPS异常高: {metrics.fps:.1f} > {self.fps_threshold_high}")
        
        # 检查CPU使用率
        if metrics.cpu_usage > self.cpu_threshold_high:
            warnings.append(f"CPU使用率过高: {metrics.cpu_usage:.1f}% > {self.cpu_threshold_high}%")
        
        # 检查内存使用
        if metrics.memory_usage_mb > self.memory_threshold_mb:
            warnings.append(f"内存使用过高: {metrics.memory_usage_mb:.1f}MB > {self.memory_threshold_mb}MB")
        
        # 检查推理时间
        if metrics.inference_time_ms > self.inference_threshold_ms:
            warnings.append(f"推理时间过长: {metrics.inference_time_ms:.1f}ms > {self.inference_threshold_ms}ms")
        
        # 检查检测延迟
        if metrics.detection_latency_ms > self.latency_threshold_ms:
            warnings.append(f"检测延迟过高: {metrics.detection_latency_ms:.1f}ms > {self.latency_threshold_ms}ms")
        
        # 检查跟踪延迟
        if metrics.tracking_latency_ms > self.latency_threshold_ms:
            warnings.append(f"跟踪延迟过高: {metrics.tracking_latency_ms:.1f}ms > {self.latency_threshold_ms}ms")
        
        # 检查数据库延迟
        if metrics.database_latency_ms > self.latency_threshold_ms:
            warnings.append(f"数据库延迟过高: {metrics.database_latency_ms:.1f}ms > {self.latency_threshold_ms}ms")
        
        # 触发警告回调
        for warning in warnings:
            self._handle_performance_warning(warning, metrics)
    
    def _handle_performance_warning(self, warning: str, metrics: PerformanceMetrics) -> None:
        """处理性能警告"""
        # 记录警告到日志
        if hasattr(self.logger, 'logger'):
            self.logger.logger.warning(f"性能警告: {warning}")
        
        # 调用所有警告回调函数
        for callback in self._warning_callbacks:
            try:
                callback(warning, metrics)
            except Exception as e:
                if hasattr(self.logger, 'logger'):
                    self.logger.logger.error(f"警告回调函数执行失败: {str(e)}")
    
    def _log_metrics(self, metrics: PerformanceMetrics) -> None:
        """记录性能指标到日志"""
        metrics_dict = {
            'fps': metrics.fps,
            'cpu_usage': metrics.cpu_usage,
            'memory_mb': metrics.memory_usage_mb,
            'inference_ms': metrics.inference_time_ms,
            'throughput_fps': metrics.throughput_fps,
            'detection_latency_ms': metrics.detection_latency_ms,
            'cache_hit_rate': metrics.cache_hit_rate
        }
        
        # 使用现有的日志记录器记录性能指标
        if hasattr(self.logger, 'log_performance_metrics'):
            self.logger.log_performance_metrics(metrics_dict)
    
    def _monitor_loop(self) -> None:
        """监控循环（后台线程）"""
        while self._monitoring:
            try:
                # 定期更新系统指标
                cpu_usage, memory_usage_mb, disk_usage_mb, active_threads = self._get_system_metrics()
                
                with self._lock:
                    self._current_metrics.cpu_usage = cpu_usage
                    self._current_metrics.memory_usage_mb = memory_usage_mb
                    self._current_metrics.disk_usage_mb = disk_usage_mb
                    self._current_metrics.active_threads = active_threads
                
                time.sleep(1.0)  # 每秒更新一次
                
            except Exception as e:
                if hasattr(self.logger, 'logger'):
                    self.logger.logger.error(f"监控循环出错: {str(e)}")
                time.sleep(1.0)
    
    def cleanup(self) -> None:
        """清理资源"""
        try:
            self.stop_monitoring()
            
            with self._lock:
                self._metrics_history.clear()
                self._frame_timestamps.clear()
                self._warning_callbacks.clear()
            
            if hasattr(self.logger, 'logger'):
                self.logger.logger.info("性能监控器资源已清理")
            
        except Exception as e:
            if hasattr(self.logger, 'logger'):
                self.logger.logger.warning(f"清理性能监控器资源时出错: {str(e)}")


if __name__ == "__main__":
    # 简单测试
    print("Testing PerformanceMonitor...")
    monitor = PerformanceMonitor()
    monitor.record_frame_processing(0.05, 5, 2)
    metrics = monitor.get_current_metrics()
    print(f"Metrics: {metrics}")
    monitor.cleanup()
    print("Test completed successfully!")