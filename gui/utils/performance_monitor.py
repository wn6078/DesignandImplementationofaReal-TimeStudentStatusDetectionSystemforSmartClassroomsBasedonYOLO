"""
PerformanceMonitor - 性能监控工具

监控UI性能指标，包括动画帧率、响应时间、内存使用等。
提供性能日志记录和性能报告功能。
"""

import logging
import time
from typing import Dict, List, Optional
from PyQt5.QtCore import QObject, QTimer, pyqtSignal
from collections import deque
import psutil
import os

# 配置日志
logger = logging.getLogger(__name__)


class PerformanceMonitor(QObject):
    """性能监控器
    
    监控和记录UI性能指标。
    
    特性:
    - 动画帧率监控
    - 响应时间监控
    - 内存使用监控
    - 性能日志记录
    - 性能报告生成
    """
    
    # 信号
    fps_updated = pyqtSignal(float)
    memory_updated = pyqtSignal(float)
    performance_warning = pyqtSignal(str)
    
    # 性能阈值
    MIN_FPS = 30  # 最小帧率
    MAX_RESPONSE_TIME = 100  # 最大响应时间（毫秒）
    MAX_MEMORY_MB = 500  # 最大内存使用（MB）
    
    def __init__(self):
        """初始化性能监控器"""
        super().__init__()
        
        # 帧率监控
        self._frame_times: deque = deque(maxlen=60)  # 保留最近60帧
        self._last_frame_time = time.time()
        self._current_fps = 0.0
        
        # 响应时间监控
        self._response_times: Dict[str, List[float]] = {}
        
        # 内存监控
        self._process = psutil.Process(os.getpid())
        self._current_memory_mb = 0.0
        self._last_memory_warning_time = 0.0  # 上次内存警告时间
        self._memory_warning_interval = 30.0  # 内存警告间隔（秒）
        
        # 性能统计
        self._stats = {
            "total_frames": 0,
            "dropped_frames": 0,
            "slow_responses": 0,
            "memory_warnings": 0
        }
        
        # 定时器：每5秒更新一次内存使用（降低频率）
        self._memory_timer = QTimer()
        self._memory_timer.timeout.connect(self._update_memory)
        self._memory_timer.start(5000)  # 5秒
        
        logger.info("PerformanceMonitor初始化完成")
    
    def record_frame(self):
        """记录一帧
        
        用于计算帧率。应在每次重绘时调用。
        """
        current_time = time.time()
        frame_time = current_time - self._last_frame_time
        self._last_frame_time = current_time
        
        # 记录帧时间
        self._frame_times.append(frame_time)
        self._stats["total_frames"] += 1
        
        # 计算当前帧率
        if len(self._frame_times) > 0:
            avg_frame_time = sum(self._frame_times) / len(self._frame_times)
            self._current_fps = 1.0 / avg_frame_time if avg_frame_time > 0 else 0.0
            
            # 发出信号
            self.fps_updated.emit(self._current_fps)
            
            # 检查帧率是否过低
            if self._current_fps < self.MIN_FPS:
                self._stats["dropped_frames"] += 1
                logger.warning(f"帧率过低: {self._current_fps:.1f} fps")
                self.performance_warning.emit(f"帧率过低: {self._current_fps:.1f} fps")
    
    def start_timing(self, operation: str):
        """开始计时操作
        
        Args:
            operation: 操作名称
        """
        if operation not in self._response_times:
            self._response_times[operation] = []
        
        # 记录开始时间
        self._response_times[operation].append(time.time())
    
    def end_timing(self, operation: str):
        """结束计时操作
        
        Args:
            operation: 操作名称
        """
        if operation not in self._response_times or not self._response_times[operation]:
            logger.warning(f"操作 '{operation}' 未开始计时")
            return
        
        # 计算响应时间
        start_time = self._response_times[operation].pop()
        response_time = (time.time() - start_time) * 1000  # 转换为毫秒
        
        # 记录响应时间
        logger.debug(f"操作 '{operation}' 响应时间: {response_time:.2f}ms")
        
        # 检查是否超过阈值
        if response_time > self.MAX_RESPONSE_TIME:
            self._stats["slow_responses"] += 1
            logger.warning(f"响应时间过长: {operation} = {response_time:.2f}ms")
            self.performance_warning.emit(f"响应时间过长: {operation} = {response_time:.2f}ms")
    
    def _update_memory(self):
        """更新内存使用"""
        try:
            # 获取当前进程内存使用（MB）
            memory_info = self._process.memory_info()
            self._current_memory_mb = memory_info.rss / 1024 / 1024
            
            # 发出信号
            self.memory_updated.emit(self._current_memory_mb)
            
            # 检查内存使用是否过高（限制警告频率）
            current_time = time.time()
            if self._current_memory_mb > self.MAX_MEMORY_MB:
                # 只在距离上次警告超过指定间隔时才发出新警告
                if current_time - self._last_memory_warning_time >= self._memory_warning_interval:
                    self._stats["memory_warnings"] += 1
                    self._last_memory_warning_time = current_time
                    logger.warning(f"内存使用过高: {self._current_memory_mb:.1f} MB")
                    self.performance_warning.emit(f"内存使用过高: {self._current_memory_mb:.1f} MB")
        
        except Exception as e:
            logger.error(f"更新内存使用时发生错误: {e}")
    
    def get_current_fps(self) -> float:
        """获取当前帧率
        
        Returns:
            float: 当前帧率
        """
        return self._current_fps
    
    def get_current_memory(self) -> float:
        """获取当前内存使用
        
        Returns:
            float: 当前内存使用（MB）
        """
        return self._current_memory_mb
    
    def get_stats(self) -> Dict:
        """获取性能统计
        
        Returns:
            Dict: 性能统计字典
        """
        return self._stats.copy()
    
    def reset_stats(self):
        """重置性能统计"""
        self._stats = {
            "total_frames": 0,
            "dropped_frames": 0,
            "slow_responses": 0,
            "memory_warnings": 0
        }
        logger.info("性能统计已重置")
    
    def log_performance_report(self):
        """记录性能报告"""
        logger.info("=== 性能报告 ===")
        logger.info(f"当前帧率: {self._current_fps:.1f} fps")
        logger.info(f"当前内存: {self._current_memory_mb:.1f} MB")
        logger.info(f"总帧数: {self._stats['total_frames']}")
        logger.info(f"丢帧数: {self._stats['dropped_frames']}")
        logger.info(f"慢响应数: {self._stats['slow_responses']}")
        logger.info(f"内存警告数: {self._stats['memory_warnings']}")
        logger.info("================")
    
    def stop(self):
        """停止性能监控"""
        self._memory_timer.stop()
        logger.info("性能监控已停止")


# 全局单例
_global_performance_monitor: Optional[PerformanceMonitor] = None


def get_performance_monitor() -> PerformanceMonitor:
    """获取全局性能监控器单例
    
    Returns:
        PerformanceMonitor: 全局性能监控器实例
    """
    global _global_performance_monitor
    
    if _global_performance_monitor is None:
        _global_performance_monitor = PerformanceMonitor()
        logger.info("创建全局性能监控器单例")
    
    return _global_performance_monitor
