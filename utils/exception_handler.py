# -*- coding: utf-8 -*-
"""
统一异常处理模块

提供统一的异常处理和日志记录功能，支持稳定性优化需求。
需求 4.5: 当异常发生时，系统应将详细错误信息记录到日志文件中
"""

import logging
import traceback
import time
from typing import Optional, Dict, Any
from datetime import datetime

from .exceptions import (
    AnalysisSystemException,
    ModelLoadError,
    VideoFileError,
    DatabaseError,
    DetectionError
)


class ExceptionHandler:
    """统一异常处理器
    
    负责处理系统中的各种异常，提供统一的日志记录和错误报告功能。
    支持异常分类、上下文记录和性能监控。
    """
    
    def __init__(self, logger: logging.Logger, enable_performance_tracking: bool = True):
        """初始化异常处理器
        
        Args:
            logger: 日志记录器实例
            enable_performance_tracking: 是否启用性能跟踪
        """
        self.logger = logger
        self.enable_performance_tracking = enable_performance_tracking
        self.exception_counts: Dict[str, int] = {}
        self.last_exception_time: Dict[str, float] = {}
        
    def handle_exception(self, exc: Exception, context: str = "", 
                        additional_info: Optional[Dict[str, Any]] = None) -> None:
        """处理异常并记录详细信息
        
        需求 4.5: 当异常发生时，系统应将详细错误信息记录到日志文件中
        
        Args:
            exc: 异常实例
            context: 异常发生的上下文描述
            additional_info: 额外的上下文信息
        """
        exc_type = type(exc).__name__
        current_time = time.time()
        
        # 更新异常统计
        self.exception_counts[exc_type] = self.exception_counts.get(exc_type, 0) + 1
        self.last_exception_time[exc_type] = current_time
        
        # 构建详细错误信息
        error_details = {
            'timestamp': datetime.now().isoformat(),
            'exception_type': exc_type,
            'exception_message': str(exc),
            'context': context,
            'traceback': traceback.format_exc(),
            'exception_count': self.exception_counts[exc_type]
        }
        
        # 添加额外信息
        if additional_info:
            error_details.update(additional_info)
            
        # 添加特定异常类型的详细信息
        if isinstance(exc, ModelLoadError):
            error_details.update({
                'model_path': getattr(exc, 'model_path', None),
                'error_details': getattr(exc, 'error_details', None)
            })
        elif isinstance(exc, VideoFileError):
            error_details.update({
                'file_path': getattr(exc, 'file_path', None),
                'error_code': getattr(exc, 'error_code', None)
            })
        elif isinstance(exc, DatabaseError):
            error_details.update({
                'db_path': getattr(exc, 'db_path', None),
                'operation': getattr(exc, 'operation', None),
                'sql_error': getattr(exc, 'sql_error', None)
            })
        elif isinstance(exc, DetectionError):
            error_details.update({
                'frame_info': getattr(exc, 'frame_info', {}),
                'model_info': getattr(exc, 'model_info', {}),
                'detection_context': getattr(exc, 'context', {})
            })
        
        # 记录错误日志
        self.log_error(error_details, exc_type)
        
    def log_error(self, error_details: Dict[str, Any], exc_type: str) -> None:
        """记录错误日志
        
        Args:
            error_details: 错误详细信息
            exc_type: 异常类型
        """
        # 格式化日志消息
        log_message = f"异常处理 - {exc_type}"
        if error_details.get('context'):
            log_message += f" | 上下文: {error_details['context']}"
        log_message += f" | 消息: {error_details['exception_message']}"
        
        # 根据异常类型选择日志级别
        if exc_type in ['ModelLoadError', 'DatabaseError']:
            self.logger.error(log_message, extra={'error_details': error_details})
        elif exc_type in ['VideoFileError', 'DetectionError']:
            self.logger.warning(log_message, extra={'error_details': error_details})
        else:
            self.logger.info(log_message, extra={'error_details': error_details})
            
        # 如果启用性能跟踪，记录异常频率
        if self.enable_performance_tracking:
            self._log_exception_frequency(exc_type)
    
    def _log_exception_frequency(self, exc_type: str) -> None:
        """记录异常频率信息
        
        Args:
            exc_type: 异常类型
        """
        count = self.exception_counts[exc_type]
        if count > 1:
            last_time = self.last_exception_time.get(exc_type, 0)
            current_time = time.time()
            frequency_info = f"异常频率监控 - {exc_type}: 总计 {count} 次"
            if last_time > 0:
                interval = current_time - last_time
                frequency_info += f", 距上次 {interval:.2f} 秒"
            
            self.logger.info(frequency_info)
    
    def get_exception_statistics(self) -> Dict[str, Any]:
        """获取异常统计信息
        
        Returns:
            Dict[str, Any]: 异常统计信息
        """
        return {
            'exception_counts': self.exception_counts.copy(),
            'last_exception_times': self.last_exception_time.copy(),
            'total_exceptions': sum(self.exception_counts.values())
        }
    
    def reset_statistics(self) -> None:
        """重置异常统计信息"""
        self.exception_counts.clear()
        self.last_exception_time.clear()
        self.logger.info("异常统计信息已重置")
    
    def is_exception_frequent(self, exc_type: str, threshold: int = 5, 
                            time_window: float = 300.0) -> bool:
        """检查异常是否频繁发生
        
        Args:
            exc_type: 异常类型
            threshold: 频率阈值（次数）
            time_window: 时间窗口（秒）
            
        Returns:
            bool: 是否频繁发生
        """
        if exc_type not in self.exception_counts:
            return False
            
        count = self.exception_counts[exc_type]
        if count < threshold:
            return False
            
        last_time = self.last_exception_time.get(exc_type, 0)
        current_time = time.time()
        
        return (current_time - last_time) < time_window


class PerformanceTracker:
    """性能跟踪器
    
    用于监控系统性能指标，支持需求 7.1: 系统应记录关键性能指标到日志文件
    """
    
    def __init__(self, logger: logging.Logger):
        """初始化性能跟踪器
        
        Args:
            logger: 日志记录器实例
        """
        self.logger = logger
        self.metrics: Dict[str, list] = {}
        self.start_times: Dict[str, float] = {}
        
    def start_timing(self, operation: str) -> None:
        """开始计时
        
        Args:
            operation: 操作名称
        """
        self.start_times[operation] = time.time()
        
    def end_timing(self, operation: str, log_result: bool = True) -> Optional[float]:
        """结束计时并记录
        
        Args:
            operation: 操作名称
            log_result: 是否记录结果到日志
            
        Returns:
            Optional[float]: 耗时（秒），如果操作未开始则返回None
        """
        if operation not in self.start_times:
            self.logger.warning(f"性能跟踪 - 操作 '{operation}' 未开始计时")
            return None
            
        elapsed_time = time.time() - self.start_times[operation]
        del self.start_times[operation]
        
        # 记录到指标历史
        if operation not in self.metrics:
            self.metrics[operation] = []
        self.metrics[operation].append(elapsed_time)
        
        # 记录日志
        if log_result:
            self.logger.info(f"性能跟踪 - {operation}: {elapsed_time:.3f}秒")
            
        return elapsed_time
    
    def record_metric(self, metric_name: str, value: float, log_result: bool = True) -> None:
        """记录性能指标
        
        Args:
            metric_name: 指标名称
            value: 指标值
            log_result: 是否记录结果到日志
        """
        if metric_name not in self.metrics:
            self.metrics[metric_name] = []
        self.metrics[metric_name].append(value)
        
        if log_result:
            self.logger.info(f"性能指标 - {metric_name}: {value}")
    
    def get_metric_summary(self, metric_name: str) -> Optional[Dict[str, float]]:
        """获取指标摘要统计
        
        Args:
            metric_name: 指标名称
            
        Returns:
            Optional[Dict[str, float]]: 统计摘要，如果指标不存在则返回None
        """
        if metric_name not in self.metrics or not self.metrics[metric_name]:
            return None
            
        values = self.metrics[metric_name]
        return {
            'count': len(values),
            'min': min(values),
            'max': max(values),
            'avg': sum(values) / len(values),
            'latest': values[-1]
        }
    
    def log_performance_summary(self) -> None:
        """记录性能摘要到日志"""
        self.logger.info("=== 性能摘要报告 ===")
        for metric_name in self.metrics:
            summary = self.get_metric_summary(metric_name)
            if summary:
                self.logger.info(
                    f"{metric_name}: 次数={summary['count']}, "
                    f"最小={summary['min']:.3f}, 最大={summary['max']:.3f}, "
                    f"平均={summary['avg']:.3f}, 最新={summary['latest']:.3f}"
                )