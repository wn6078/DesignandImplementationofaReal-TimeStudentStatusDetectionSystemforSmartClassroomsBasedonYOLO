# -*- coding: utf-8 -*-
"""
系统监控器模块

提供性能指标收集、异常检测和启动过程监控功能。
需求 7.1: 当系统运行时，系统应记录关键性能指标到日志文件
需求 7.2: 当检测到性能异常时，系统应生成警告信息
需求 7.3: 当内存使用超过阈值时，系统应记录内存使用情况
需求 7.5: 当系统启动时，系统应记录初始化各阶段的耗时信息
"""

import time
import threading
import psutil
import logging
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from collections import deque
from PyQt5.QtCore import QObject, pyqtSignal, QTimer

from utils.log_manager import SystemMonitorLogger
from utils.config_manager import ConfigManager


@dataclass
class PerformanceMetrics:
    """性能指标数据类"""
    timestamp: float
    fps: float = 0.0
    detection_latency_ms: float = 0.0
    memory_usage_mb: float = 0.0
    cpu_usage_percent: float = 0.0
    database_operation_ms: float = 0.0
    frame_processing_ms: float = 0.0
    active_threads: int = 0
    cache_hit_rate: float = 0.0


@dataclass
class StartupPhase:
    """启动阶段数据类"""
    name: str
    start_time: float
    end_time: Optional[float] = None
    duration: Optional[float] = None
    success: bool = True
    error_message: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)


class SystemMonitor(QObject):
    """系统监控器
    
    实现性能指标收集、异常检测和启动过程监控。
    需求 7.1: 当系统运行时，系统应记录关键性能指标到日志文件
    需求 7.2: 当检测到性能异常时，系统应生成警告信息
    需求 7.3: 当内存使用超过阈值时，系统应记录内存使用情况
    需求 7.5: 当系统启动时，系统应记录初始化各阶段的耗时信息
    """
    
    # 信号定义
    performance_warning = pyqtSignal(str, dict)  # 性能警告信号 (警告信息, 详细数据)
    memory_threshold_exceeded = pyqtSignal(float)  # 内存阈值超出信号 (内存使用MB)
    slow_operation_detected = pyqtSignal(str, float)  # 慢操作检测信号 (操作名称, 耗时ms)
    startup_phase_completed = pyqtSignal(str, float)  # 启动阶段完成信号 (阶段名称, 耗时)
    metrics_updated = pyqtSignal(object)  # 性能指标更新信号 (PerformanceMetrics对象)
    
    def __init__(self, config_manager: Optional[ConfigManager] = None):
        """初始化系统监控器
        
        Args:
            config_manager: 配置管理器实例
        """
        super().__init__()
        
        # 配置管理
        self.config_manager = config_manager or ConfigManager()
        self._load_configuration()
        
        # 日志管理
        self.logger = SystemMonitorLogger("system_monitor")
        
        # 系统监控
        self.process = psutil.Process()
        self.system_start_time = time.time()
        
        # 性能指标收集
        self.metrics_history: deque = deque(maxlen=self.max_history_size)
        self.current_metrics = PerformanceMetrics(timestamp=time.time())
        
        # FPS计算
        self.frame_times: deque = deque(maxlen=30)
        self.last_frame_time = 0.0
        
        # 启动阶段监控
        self.startup_phases: List[StartupPhase] = []
        self.current_startup_phase: Optional[StartupPhase] = None
        
        # 性能阈值
        self.performance_thresholds = {
            'fps_min': 15.0,
            'fps_max': 60.0,
            'memory_mb_max': 2048.0,
            'detection_latency_ms_max': 200.0,
            'database_operation_ms_max': 1000.0,
            'cpu_usage_percent_max': 80.0
        }
        
        # 监控状态
        self.is_monitoring = False
        self.monitoring_interval = 1.0  # 秒
        
        # 定时器
        self.monitoring_timer = QTimer()
        self.monitoring_timer.timeout.connect(self._collect_metrics)
        
        # 线程安全
        self._lock = threading.RLock()
        
        # 统计信息
        self.total_warnings_generated = 0
        self.total_slow_operations = 0
        self.total_memory_warnings = 0
        
        self.logger.logger.info("系统监控器初始化完成")
    
    def _load_configuration(self) -> None:
        """从配置文件加载监控设置"""
        try:
            # 加载监控配置
            monitor_config = self.config_manager.get('monitoring', {})
            
            # 监控间隔
            self.monitoring_interval = monitor_config.get('interval_seconds', 1.0)
            
            # 历史数据大小
            self.max_history_size = monitor_config.get('max_history_size', 300)
            
            # 性能阈值
            thresholds = monitor_config.get('performance_thresholds', {})
            self.performance_thresholds.update(thresholds)
            
        except Exception as e:
            # 使用默认配置
            self.monitoring_interval = 1.0
            self.max_history_size = 300
    
    def start_monitoring(self) -> None:
        """开始系统监控
        
        需求 7.1: 当系统运行时，系统应记录关键性能指标到日志文件
        """
        with self._lock:
            if self.is_monitoring:
                return
            
            self.is_monitoring = True
            
            # 启动定时器
            self.monitoring_timer.start(int(self.monitoring_interval * 1000))
            
            self.logger.logger.info(f"系统监控已启动，监控间隔: {self.monitoring_interval}秒")
    
    def stop_monitoring(self) -> None:
        """停止系统监控"""
        with self._lock:
            if not self.is_monitoring:
                return
            
            self.is_monitoring = False
            
            # 停止定时器
            self.monitoring_timer.stop()
            
            self.logger.logger.info("系统监控已停止")
    
    def _collect_metrics(self) -> None:
        """收集性能指标
        
        需求 7.1: 当系统运行时，系统应记录关键性能指标到日志文件
        """
        try:
            with self._lock:
                # 创建新的性能指标
                metrics = PerformanceMetrics(timestamp=time.time())
                
                # 收集系统指标
                self._collect_system_metrics(metrics)
                
                # 收集应用指标
                self._collect_application_metrics(metrics)
                
                # 更新当前指标
                self.current_metrics = metrics
                
                # 添加到历史记录
                self.metrics_history.append(metrics)
                
                # 记录到日志
                self._log_performance_metrics(metrics)
                
                # 检查性能异常
                self._check_performance_thresholds(metrics)
                
                # 发射信号
                self.metrics_updated.emit(metrics)
                
        except Exception as e:
            self.logger.logger.error(f"收集性能指标时出错: {str(e)}")
    
    def _collect_system_metrics(self, metrics: PerformanceMetrics) -> None:
        """收集系统级指标
        
        Args:
            metrics: 性能指标对象
        """
        try:
            # 内存使用
            memory_info = self.process.memory_info()
            metrics.memory_usage_mb = memory_info.rss / 1024 / 1024
            
            # CPU使用率
            metrics.cpu_usage_percent = self.process.cpu_percent()
            
            # 活跃线程数
            metrics.active_threads = self.process.num_threads()
            
        except Exception as e:
            self.logger.logger.warning(f"收集系统指标时出错: {str(e)}")
    
    def _collect_application_metrics(self, metrics: PerformanceMetrics) -> None:
        """收集应用级指标
        
        Args:
            metrics: 性能指标对象
        """
        try:
            # FPS计算
            if len(self.frame_times) > 1:
                avg_frame_time = sum(self.frame_times) / len(self.frame_times)
                metrics.fps = 1.0 / avg_frame_time if avg_frame_time > 0 else 0.0
            
            # 其他指标将通过外部调用更新
            
        except Exception as e:
            self.logger.logger.warning(f"收集应用指标时出错: {str(e)}")
    
    def _log_performance_metrics(self, metrics: PerformanceMetrics) -> None:
        """记录性能指标到日志
        
        Args:
            metrics: 性能指标对象
        """
        metrics_dict = {
            'fps': metrics.fps,
            'memory_mb': metrics.memory_usage_mb,
            'cpu_percent': metrics.cpu_usage_percent,
            'detection_latency_ms': metrics.detection_latency_ms,
            'database_operation_ms': metrics.database_operation_ms,
            'active_threads': metrics.active_threads,
            'cache_hit_rate': metrics.cache_hit_rate
        }
        
        self.logger.log_performance_metrics(metrics_dict)
    
    def _check_performance_thresholds(self, metrics: PerformanceMetrics) -> None:
        """检查性能阈值
        
        需求 7.2: 当检测到性能异常时，系统应生成警告信息
        需求 7.3: 当内存使用超过阈值时，系统应记录内存使用情况
        
        Args:
            metrics: 性能指标对象
        """
        warnings = []
        
        # 检查FPS
        if metrics.fps > 0:
            if metrics.fps < self.performance_thresholds['fps_min']:
                warning = f"FPS过低: {metrics.fps:.1f} < {self.performance_thresholds['fps_min']}"
                warnings.append(warning)
            elif metrics.fps > self.performance_thresholds['fps_max']:
                warning = f"FPS异常高: {metrics.fps:.1f} > {self.performance_thresholds['fps_max']}"
                warnings.append(warning)
        
        # 检查内存使用
        if metrics.memory_usage_mb > self.performance_thresholds['memory_mb_max']:
            warning = f"内存使用过高: {metrics.memory_usage_mb:.1f}MB > {self.performance_thresholds['memory_mb_max']}MB"
            warnings.append(warning)
            self.total_memory_warnings += 1
            
            # 记录内存使用情况
            self.logger.log_memory_usage(
                metrics.memory_usage_mb,
                {
                    'cpu_percent': metrics.cpu_usage_percent,
                    'active_threads': metrics.active_threads,
                    'timestamp': metrics.timestamp
                }
            )
            
            # 发射内存阈值信号
            self.memory_threshold_exceeded.emit(metrics.memory_usage_mb)
        
        # 检查检测延迟
        if metrics.detection_latency_ms > self.performance_thresholds['detection_latency_ms_max']:
            warning = f"检测延迟过高: {metrics.detection_latency_ms:.1f}ms > {self.performance_thresholds['detection_latency_ms_max']}ms"
            warnings.append(warning)
        
        # 检查数据库操作时间
        if metrics.database_operation_ms > self.performance_thresholds['database_operation_ms_max']:
            warning = f"数据库操作过慢: {metrics.database_operation_ms:.1f}ms > {self.performance_thresholds['database_operation_ms_max']}ms"
            warnings.append(warning)
        
        # 检查CPU使用率
        if metrics.cpu_usage_percent > self.performance_thresholds['cpu_usage_percent_max']:
            warning = f"CPU使用率过高: {metrics.cpu_usage_percent:.1f}% > {self.performance_thresholds['cpu_usage_percent_max']}%"
            warnings.append(warning)
        
        # 处理警告
        for warning in warnings:
            self._handle_performance_warning(warning, metrics)
    
    def _handle_performance_warning(self, warning: str, metrics: PerformanceMetrics) -> None:
        """处理性能警告
        
        Args:
            warning: 警告信息
            metrics: 性能指标对象
        """
        self.total_warnings_generated += 1
        
        # 记录警告
        self.logger.log_performance_warning(warning)
        
        # 发射警告信号
        warning_details = {
            'timestamp': metrics.timestamp,
            'fps': metrics.fps,
            'memory_mb': metrics.memory_usage_mb,
            'cpu_percent': metrics.cpu_usage_percent,
            'detection_latency_ms': metrics.detection_latency_ms
        }
        self.performance_warning.emit(warning, warning_details)
    
    def record_frame_processing(self) -> None:
        """记录帧处理时间（用于FPS计算）"""
        current_time = time.time()
        
        if self.last_frame_time > 0:
            frame_time = current_time - self.last_frame_time
            self.frame_times.append(frame_time)
        
        self.last_frame_time = current_time
    
    def record_detection_latency(self, latency_ms: float) -> None:
        """记录检测延迟
        
        Args:
            latency_ms: 检测延迟（毫秒）
        """
        with self._lock:
            self.current_metrics.detection_latency_ms = latency_ms
    
    def record_database_operation(self, operation_name: str, duration_ms: float) -> None:
        """记录数据库操作时间
        
        需求 7.4: 当数据库操作耗时过长时，系统应记录慢查询信息
        
        Args:
            operation_name: 操作名称
            duration_ms: 操作耗时（毫秒）
        """
        with self._lock:
            self.current_metrics.database_operation_ms = duration_ms
            
            # 检查是否为慢操作
            if duration_ms > self.performance_thresholds['database_operation_ms_max']:
                self.total_slow_operations += 1
                
                # 记录慢操作
                self.logger.log_slow_operation(
                    operation_name,
                    duration_ms,
                    {'timestamp': time.time()}
                )
                
                # 发射慢操作信号
                self.slow_operation_detected.emit(operation_name, duration_ms)
    
    def record_cache_hit_rate(self, hit_rate: float) -> None:
        """记录缓存命中率
        
        Args:
            hit_rate: 缓存命中率 (0.0-1.0)
        """
        with self._lock:
            self.current_metrics.cache_hit_rate = hit_rate
    
    def start_startup_phase(self, phase_name: str, details: Optional[Dict[str, Any]] = None) -> None:
        """开始启动阶段监控
        
        需求 7.5: 当系统启动时，系统应记录初始化各阶段的耗时信息
        
        Args:
            phase_name: 阶段名称
            details: 阶段详细信息
        """
        with self._lock:
            # 结束当前阶段（如果有）
            if self.current_startup_phase and self.current_startup_phase.end_time is None:
                self.end_startup_phase(success=True)
            
            # 开始新阶段
            phase = StartupPhase(
                name=phase_name,
                start_time=time.time(),
                details=details or {}
            )
            
            self.current_startup_phase = phase
            self.startup_phases.append(phase)
            
            self.logger.logger.info(f"启动阶段开始: {phase_name}")
    
    def end_startup_phase(self, success: bool = True, error_message: Optional[str] = None) -> Optional[float]:
        """结束当前启动阶段
        
        Args:
            success: 是否成功
            error_message: 错误信息（如果失败）
            
        Returns:
            Optional[float]: 阶段耗时（秒），如果没有当前阶段则返回None
        """
        with self._lock:
            if self.current_startup_phase is None:
                return None
            
            # 更新阶段信息
            self.current_startup_phase.end_time = time.time()
            self.current_startup_phase.duration = (
                self.current_startup_phase.end_time - self.current_startup_phase.start_time
            )
            self.current_startup_phase.success = success
            self.current_startup_phase.error_message = error_message
            
            # 记录到日志
            self.logger.log_startup_phase(
                self.current_startup_phase.name,
                self.current_startup_phase.duration,
                {
                    'success': success,
                    'error_message': error_message,
                    **self.current_startup_phase.details
                }
            )
            
            # 发射信号
            self.startup_phase_completed.emit(
                self.current_startup_phase.name,
                self.current_startup_phase.duration
            )
            
            duration = self.current_startup_phase.duration
            phase_name = self.current_startup_phase.name
            
            # 清除当前阶段
            self.current_startup_phase = None
            
            self.logger.logger.info(f"启动阶段完成: {phase_name}, 耗时: {duration:.3f}秒, 成功: {success}")
            
            return duration
    
    def get_current_metrics(self) -> PerformanceMetrics:
        """获取当前性能指标
        
        Returns:
            PerformanceMetrics: 当前性能指标
        """
        with self._lock:
            return self.current_metrics
    
    def get_metrics_history(self, last_n: Optional[int] = None) -> List[PerformanceMetrics]:
        """获取性能指标历史
        
        Args:
            last_n: 获取最近N条记录，None表示获取全部
            
        Returns:
            List[PerformanceMetrics]: 性能指标历史列表
        """
        with self._lock:
            history = list(self.metrics_history)
            if last_n is not None:
                history = history[-last_n:]
            return history
    
    def get_startup_phases(self) -> List[StartupPhase]:
        """获取启动阶段信息
        
        Returns:
            List[StartupPhase]: 启动阶段列表
        """
        with self._lock:
            return self.startup_phases.copy()
    
    def get_system_uptime(self) -> float:
        """获取系统运行时间
        
        Returns:
            float: 运行时间（秒）
        """
        return time.time() - self.system_start_time
    
    def get_monitoring_statistics(self) -> Dict[str, Any]:
        """获取监控统计信息
        
        Returns:
            Dict[str, Any]: 监控统计数据
        """
        with self._lock:
            total_startup_time = sum(
                phase.duration for phase in self.startup_phases 
                if phase.duration is not None
            )
            
            successful_phases = sum(
                1 for phase in self.startup_phases if phase.success
            )
            
            return {
                'is_monitoring': self.is_monitoring,
                'monitoring_interval': self.monitoring_interval,
                'system_uptime': self.get_system_uptime(),
                'metrics_collected': len(self.metrics_history),
                'startup_phases_count': len(self.startup_phases),
                'successful_startup_phases': successful_phases,
                'total_startup_time': total_startup_time,
                'total_warnings_generated': self.total_warnings_generated,
                'total_slow_operations': self.total_slow_operations,
                'total_memory_warnings': self.total_memory_warnings,
                'performance_thresholds': self.performance_thresholds.copy()
            }
    
    def set_performance_threshold(self, metric_name: str, threshold_value: float) -> None:
        """设置性能阈值
        
        Args:
            metric_name: 指标名称
            threshold_value: 阈值
        """
        if metric_name in self.performance_thresholds:
            old_value = self.performance_thresholds[metric_name]
            self.performance_thresholds[metric_name] = threshold_value
            self.logger.logger.info(f"性能阈值更新: {metric_name} {old_value} -> {threshold_value}")
        else:
            self.logger.logger.warning(f"未知的性能指标: {metric_name}")
    
    def reset_statistics(self) -> None:
        """重置统计信息"""
        with self._lock:
            self.total_warnings_generated = 0
            self.total_slow_operations = 0
            self.total_memory_warnings = 0
            self.metrics_history.clear()
            self.frame_times.clear()
            
            self.logger.logger.info("监控统计信息已重置")
    
    def cleanup(self) -> None:
        """清理资源"""
        try:
            # 停止监控
            self.stop_monitoring()
            
            # 结束当前启动阶段
            if self.current_startup_phase:
                self.end_startup_phase(success=True)
            
            # 清理数据
            with self._lock:
                self.metrics_history.clear()
                self.frame_times.clear()
                self.startup_phases.clear()
            
            self.logger.logger.info("系统监控器资源已清理")
            
        except Exception as e:
            self.logger.logger.warning(f"清理系统监控器资源时出错: {str(e)}")