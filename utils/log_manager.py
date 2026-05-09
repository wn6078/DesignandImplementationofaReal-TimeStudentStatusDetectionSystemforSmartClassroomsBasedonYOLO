"""
日志管理模块

提供统一的日志配置和管理功能，支持性能监控和异常处理。
需求 7.1: 当系统运行时，系统应记录关键性能指标到日志文件
"""

import logging
import os
import json
import time
from logging.handlers import RotatingFileHandler
from typing import Dict, Any, Optional


class LogManager:
    """日志管理器 - 负责设置和管理系统日志"""
    
    @staticmethod
    def setup_logger(name: str, log_file: str, 
                    level: int = logging.INFO) -> logging.Logger:
        """设置日志器
        
        配置一个日志器，包含文件输出（带轮转）和控制台输出。
        
        Args:
            name: 日志器名称
            log_file: 日志文件路径
            level: 日志级别，默认为 INFO
            
        Returns:
            logging.Logger: 配置好的日志器
        """
        # 创建日志器
        logger = logging.getLogger(name)
        logger.setLevel(level)
        
        # 如果日志器已经有处理器，说明已经配置过，直接返回
        if logger.handlers:
            return logger
        
        # 确保日志文件目录存在
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)
        
        # 设置统一的日志格式
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        # 配置文件处理器（RotatingFileHandler）
        # 单个文件最大 10MB，保留 5 个备份
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        # 配置控制台处理器（StreamHandler）
        # WARNING 级别及以上输出到控制台
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.WARNING)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
        
        return logger
    
    @staticmethod
    def setup_performance_logger(name: str, log_file: str) -> logging.Logger:
        """设置性能监控专用日志器
        
        需求 7.1: 当系统运行时，系统应记录关键性能指标到日志文件
        
        Args:
            name: 日志器名称
            log_file: 日志文件路径
            
        Returns:
            logging.Logger: 配置好的性能日志器
        """
        # 创建性能日志器
        perf_logger = logging.getLogger(name)
        perf_logger.setLevel(logging.INFO)
        
        # 如果日志器已经有处理器，说明已经配置过，直接返回
        if perf_logger.handlers:
            return perf_logger
        
        # 确保日志文件目录存在
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)
        
        # 设置性能日志专用格式（包含更多性能相关信息）
        perf_formatter = PerformanceLogFormatter()
        
        # 配置性能日志文件处理器
        perf_file_handler = RotatingFileHandler(
            log_file,
            maxBytes=20 * 1024 * 1024,  # 20MB，性能日志可能更大
            backupCount=10,
            encoding='utf-8'
        )
        perf_file_handler.setLevel(logging.INFO)
        perf_file_handler.setFormatter(perf_formatter)
        perf_logger.addHandler(perf_file_handler)
        
        # 性能日志不输出到控制台，避免干扰
        perf_logger.propagate = False
        
        return perf_logger


class PerformanceLogFormatter(logging.Formatter):
    """性能日志专用格式化器
    
    支持结构化的性能数据记录，便于后续分析。
    """
    
    def __init__(self):
        super().__init__()
        
    def format(self, record: logging.LogRecord) -> str:
        """格式化日志记录
        
        Args:
            record: 日志记录
            
        Returns:
            str: 格式化后的日志字符串
        """
        # 基础时间戳和级别信息
        timestamp = self.formatTime(record)
        level = record.levelname
        message = record.getMessage()
        
        # 构建基础日志行
        log_line = f"{timestamp} - {level} - {message}"
        
        # 如果有额外的性能数据，添加到日志中
        if hasattr(record, 'performance_data'):
            perf_data = record.performance_data
            if isinstance(perf_data, dict):
                # 将性能数据序列化为JSON
                perf_json = json.dumps(perf_data, ensure_ascii=False, separators=(',', ':'))
                log_line += f" | PERF_DATA: {perf_json}"
        
        # 如果有错误详情，添加到日志中
        if hasattr(record, 'error_details'):
            error_details = record.error_details
            if isinstance(error_details, dict):
                # 将错误详情序列化为JSON
                error_json = json.dumps(error_details, ensure_ascii=False, separators=(',', ':'))
                log_line += f" | ERROR_DETAILS: {error_json}"
        
        return log_line


class SystemMonitorLogger:
    """系统监控日志器
    
    专门用于记录系统监控和诊断信息。
    需求 7.1, 7.2, 7.3, 7.5: 系统监控与诊断相关需求
    """
    
    def __init__(self, logger_name: str = "system_monitor"):
        """初始化系统监控日志器
        
        Args:
            logger_name: 日志器名称
        """
        self.logger = LogManager.setup_performance_logger(
            logger_name, 
            "logs/system_monitor.log"
        )
        self.startup_time = time.time()
        self.performance_thresholds = {
            'fps': {'min': 15.0, 'max': 60.0},
            'memory_mb': {'max': 2048.0},
            'detection_latency_ms': {'max': 200.0},
            'db_operation_ms': {'max': 1000.0}
        }
    
    def log_startup_phase(self, phase: str, duration: float, details: Optional[Dict[str, Any]] = None) -> None:
        """记录启动阶段耗时
        
        需求 7.5: 当系统启动时，系统应记录初始化各阶段的耗时信息
        
        Args:
            phase: 启动阶段名称
            duration: 耗时（秒）
            details: 额外详情
        """
        perf_data = {
            'type': 'startup_phase',
            'phase': phase,
            'duration_seconds': duration,
            'timestamp': time.time()
        }
        
        if details:
            perf_data.update(details)
        
        self.logger.info(
            f"启动阶段 - {phase}: {duration:.3f}秒",
            extra={'performance_data': perf_data}
        )
    
    def log_performance_metrics(self, metrics: Dict[str, float]) -> None:
        """记录性能指标
        
        需求 7.1: 当系统运行时，系统应记录关键性能指标到日志文件
        
        Args:
            metrics: 性能指标字典
        """
        perf_data = {
            'type': 'performance_metrics',
            'metrics': metrics,
            'timestamp': time.time(),
            'uptime_seconds': time.time() - self.startup_time
        }
        
        # 检查是否有性能异常
        warnings = self._check_performance_thresholds(metrics)
        if warnings:
            perf_data['warnings'] = warnings
        
        self.logger.info(
            f"性能指标 - FPS: {metrics.get('fps', 0):.1f}, "
            f"内存: {metrics.get('memory_mb', 0):.1f}MB, "
            f"延迟: {metrics.get('detection_latency_ms', 0):.1f}ms",
            extra={'performance_data': perf_data}
        )
        
        # 如果有警告，单独记录
        for warning in warnings:
            self.log_performance_warning(warning)
    
    def log_performance_warning(self, warning: str) -> None:
        """记录性能警告
        
        需求 7.2: 当检测到性能异常时，系统应生成警告信息
        
        Args:
            warning: 警告信息
        """
        self.logger.warning(f"性能警告 - {warning}")
    
    def log_memory_usage(self, memory_mb: float, details: Optional[Dict[str, Any]] = None) -> None:
        """记录内存使用情况
        
        需求 7.3: 当内存使用超过阈值时，系统应记录内存使用情况
        
        Args:
            memory_mb: 内存使用量（MB）
            details: 额外的内存详情
        """
        perf_data = {
            'type': 'memory_usage',
            'memory_mb': memory_mb,
            'timestamp': time.time()
        }
        
        if details:
            perf_data.update(details)
        
        # 检查内存阈值
        threshold = self.performance_thresholds['memory_mb']['max']
        if memory_mb > threshold:
            perf_data['threshold_exceeded'] = True
            self.logger.warning(
                f"内存使用超过阈值 - 当前: {memory_mb:.1f}MB, 阈值: {threshold:.1f}MB",
                extra={'performance_data': perf_data}
            )
        else:
            self.logger.info(
                f"内存使用 - {memory_mb:.1f}MB",
                extra={'performance_data': perf_data}
            )
    
    def log_slow_operation(self, operation: str, duration_ms: float, details: Optional[Dict[str, Any]] = None) -> None:
        """记录慢操作
        
        需求 7.4: 当数据库操作耗时过长时，系统应记录慢查询信息
        
        Args:
            operation: 操作名称
            duration_ms: 耗时（毫秒）
            details: 操作详情
        """
        perf_data = {
            'type': 'slow_operation',
            'operation': operation,
            'duration_ms': duration_ms,
            'timestamp': time.time()
        }
        
        if details:
            perf_data.update(details)
        
        self.logger.warning(
            f"慢操作检测 - {operation}: {duration_ms:.1f}ms",
            extra={'performance_data': perf_data}
        )
    
    def _check_performance_thresholds(self, metrics: Dict[str, float]) -> list:
        """检查性能指标是否超过阈值
        
        Args:
            metrics: 性能指标
            
        Returns:
            list: 警告信息列表
        """
        warnings = []
        
        for metric_name, value in metrics.items():
            if metric_name in self.performance_thresholds:
                thresholds = self.performance_thresholds[metric_name]
                
                if 'min' in thresholds and value < thresholds['min']:
                    warnings.append(f"{metric_name} 低于最小阈值: {value} < {thresholds['min']}")
                
                if 'max' in thresholds and value > thresholds['max']:
                    warnings.append(f"{metric_name} 超过最大阈值: {value} > {thresholds['max']}")
        
        return warnings
