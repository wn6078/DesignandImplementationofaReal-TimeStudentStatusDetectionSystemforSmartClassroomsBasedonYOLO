# -*- coding: utf-8 -*-
"""
模型预热线程模块

提供模型预热的多线程实现，在后台执行模型预热操作。
需求 3.1: 系统应自动开始模型预热过程
需求 3.2: 在后台线程中执行预热操作
需求 3.3: 显示预热完成状态
需求 3.5: 集成错误处理和重试机制
"""

import time
import logging
from typing import Optional, Dict, Any
from PyQt5.QtCore import QThread, pyqtSignal

from utils.exceptions import ModelLoadError
from utils.exception_handler import ExceptionHandler


class ModelWarmupThread(QThread):
    """模型预热线程
    
    创建专门的模型预热线程，在后台执行模型预热操作。
    实现需求 3.1: 系统应自动开始模型预热过程
    实现需求 3.2: 在后台线程中执行预热操作
    实现需求 3.3: 显示预热完成状态
    实现需求 3.5: 集成错误处理和重试机制
    """
    
    # 信号定义 - 用于线程安全的状态通知
    warmup_started = pyqtSignal()  # 预热开始信号
    warmup_progress = pyqtSignal(int, str)  # 预热进度信号 (progress%, message)
    warmup_completed = pyqtSignal(float)  # 预热完成信号 (duration)
    warmup_failed = pyqtSignal(str)  # 预热失败信号 (error_message)
    error_occurred = pyqtSignal(str)  # 通用错误信号
    retry_attempt = pyqtSignal(int, int)  # 重试信号 (current_attempt, max_attempts)
    
    def __init__(self, model_manager: 'ModelManager', 
                 exception_handler: Optional[ExceptionHandler] = None,
                 max_retries: int = 3, retry_delay: float = 2.0):
        """初始化模型预热线程
        
        Args:
            model_manager: 模型管理器实例
            exception_handler: 异常处理器实例
            max_retries: 最大重试次数
            retry_delay: 重试延迟时间（秒）
        """
        super().__init__()
        
        # 核心组件
        self.model_manager = model_manager
        self.exception_handler = exception_handler
        self.logger = logging.getLogger(__name__)
        
        # 线程控制
        self.should_stop = False
        self.is_warming_up = False
        
        # 重试机制
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.current_retry = 0
        
        # 预热状态
        self.warmup_start_time: Optional[float] = None
        self.warmup_duration: Optional[float] = None
        self.last_error: Optional[str] = None
        
        # 预热阶段定义
        self.warmup_phases = [
            ("检查模型文件", self._check_model_file),
            ("加载模型", self._load_model),
            ("执行预热推理", self._perform_warmup_inference),
            ("验证预热效果", self._validate_warmup)
        ]
    
    def run(self) -> None:
        """线程主执行函数
        
        需求 3.2: 在后台线程中执行预热操作
        需求 3.5: 集成错误处理和重试机制
        """
        try:
            self.logger.info("模型预热线程开始运行")
            self.is_warming_up = True
            self.should_stop = False
            self.current_retry = 0
            
            # 发射预热开始信号
            self.warmup_started.emit()
            
            # 执行预热流程（带重试机制）
            success = self._execute_warmup_with_retry()
            
            if success:
                self.logger.info(f"模型预热成功完成，耗时: {self.warmup_duration:.2f}秒")
                self.warmup_completed.emit(self.warmup_duration)
            else:
                error_msg = f"模型预热失败，已重试{self.current_retry}次"
                self.logger.error(error_msg)
                self.warmup_failed.emit(error_msg)
                
        except Exception as e:
            self._handle_critical_error(e, "模型预热线程运行时发生严重错误")
        finally:
            self.is_warming_up = False
            self.logger.info("模型预热线程已结束")
    
    def stop_warmup(self) -> None:
        """停止预热过程
        
        线程安全的停止机制
        """
        self.logger.info("请求停止模型预热")
        self.should_stop = True
    
    def _execute_warmup_with_retry(self) -> bool:
        """执行带重试机制的预热流程
        
        需求 3.5: 集成错误处理和重试机制
        
        Returns:
            bool: 预热是否成功
        """
        for attempt in range(self.max_retries + 1):
            if self.should_stop:
                self.logger.info("预热过程被用户停止")
                return False
            
            self.current_retry = attempt
            
            if attempt > 0:
                # 发射重试信号
                self.retry_attempt.emit(attempt, self.max_retries)
                self.logger.info(f"开始第{attempt}次重试预热")
                
                # 等待重试延迟
                self._wait_with_stop_check(self.retry_delay)
                if self.should_stop:
                    return False
            
            try:
                # 执行预热流程
                if self._execute_warmup_phases():
                    return True
                    
            except ModelLoadError as e:
                self._handle_model_error(e, attempt)
                if attempt >= self.max_retries:
                    return False
            except Exception as e:
                self._handle_warmup_error(e, attempt)
                if attempt >= self.max_retries:
                    return False
        
        return False
    
    def _execute_warmup_phases(self) -> bool:
        """执行预热阶段
        
        需求 3.3: 显示预热完成状态
        
        Returns:
            bool: 所有阶段是否成功完成
        """
        self.warmup_start_time = time.time()
        total_phases = len(self.warmup_phases)
        
        for i, (phase_name, phase_func) in enumerate(self.warmup_phases):
            if self.should_stop:
                return False
            
            # 更新进度
            progress = int((i / total_phases) * 100)
            self.warmup_progress.emit(progress, f"正在{phase_name}...")
            
            self.logger.info(f"执行预热阶段: {phase_name}")
            
            try:
                # 执行阶段函数
                if not phase_func():
                    self.logger.error(f"预热阶段失败: {phase_name}")
                    return False
                    
            except Exception as e:
                self.logger.error(f"预热阶段异常: {phase_name} - {str(e)}")
                raise
        
        # 计算预热耗时
        self.warmup_duration = time.time() - self.warmup_start_time
        
        # 发射完成进度
        self.warmup_progress.emit(100, "预热完成")
        
        return True
    
    def _check_model_file(self) -> bool:
        """检查模型文件阶段
        
        Returns:
            bool: 检查是否通过
        """
        try:
            model_path = self.model_manager.model_path
            
            # 检查文件是否存在
            import os
            if not os.path.exists(model_path):
                raise ModelLoadError(
                    f"模型文件不存在: {model_path}",
                    model_path=model_path,
                    error_details={'phase': 'file_check', 'file_exists': False}
                )
            
            # 检查文件大小
            file_size = os.path.getsize(model_path)
            if file_size == 0:
                raise ModelLoadError(
                    f"模型文件为空: {model_path}",
                    model_path=model_path,
                    error_details={'phase': 'file_check', 'file_size': file_size}
                )
            
            self.logger.info(f"模型文件检查通过: {model_path} (大小: {file_size / 1024 / 1024:.2f}MB)")
            return True
            
        except Exception as e:
            self.logger.error(f"模型文件检查失败: {str(e)}")
            raise
    
    def _load_model(self) -> bool:
        """加载模型阶段
        
        Returns:
            bool: 加载是否成功
        """
        try:
            # 如果模型已加载，跳过此阶段
            if self.model_manager.is_model_loaded():
                self.logger.info("模型已加载，跳过加载阶段")
                return True
            
            # 加载模型
            success = self.model_manager.load_model()
            if not success:
                raise ModelLoadError(
                    "模型加载失败",
                    model_path=self.model_manager.model_path,
                    error_details={'phase': 'model_load'}
                )
            
            self.logger.info("模型加载阶段完成")
            return True
            
        except Exception as e:
            self.logger.error(f"模型加载阶段失败: {str(e)}")
            raise
    
    def _perform_warmup_inference(self) -> bool:
        """执行预热推理阶段
        
        Returns:
            bool: 预热推理是否成功
        """
        try:
            # 执行模型预热
            success = self.model_manager.warmup_model()
            if not success:
                warmup_status = self.model_manager.get_warmup_status()
                error_msg = warmup_status.get('warmup_error', '未知错误')
                raise Exception(f"模型预热失败: {error_msg}")
            
            self.logger.info("预热推理阶段完成")
            return True
            
        except Exception as e:
            self.logger.error(f"预热推理阶段失败: {str(e)}")
            raise
    
    def _validate_warmup(self) -> bool:
        """验证预热效果阶段
        
        Returns:
            bool: 验证是否通过
        """
        try:
            # 检查模型是否准备就绪
            if not self.model_manager.is_model_ready():
                raise Exception("模型预热后仍未准备就绪")
            
            # 获取预热状态
            warmup_status = self.model_manager.get_warmup_status()
            if not warmup_status['is_warmed_up']:
                raise Exception("模型预热状态验证失败")
            
            # 记录预热信息
            warmup_duration = warmup_status.get('warmup_duration', 0)
            self.logger.info(f"预热效果验证通过，模型预热耗时: {warmup_duration:.2f}秒")
            
            return True
            
        except Exception as e:
            self.logger.error(f"预热效果验证失败: {str(e)}")
            raise
    
    def _wait_with_stop_check(self, duration: float) -> None:
        """带停止检查的等待
        
        Args:
            duration: 等待时间（秒）
        """
        end_time = time.time() + duration
        while time.time() < end_time and not self.should_stop:
            self.msleep(100)  # 每100ms检查一次停止标志
    
    def _handle_model_error(self, error: ModelLoadError, attempt: int) -> None:
        """处理模型加载错误
        
        Args:
            error: 模型加载错误
            attempt: 当前尝试次数
        """
        self.last_error = str(error)
        error_msg = f"模型加载错误 (尝试 {attempt + 1}/{self.max_retries + 1}): {str(error)}"
        
        self.logger.error(error_msg)
        
        if self.exception_handler:
            self.exception_handler.handle_exception(
                error, "ModelWarmupThread._execute_warmup_phases",
                {'attempt': attempt, 'max_retries': self.max_retries}
            )
        
        # 发射错误信号
        self.error_occurred.emit(error_msg)
    
    def _handle_warmup_error(self, error: Exception, attempt: int) -> None:
        """处理预热错误
        
        Args:
            error: 预热错误
            attempt: 当前尝试次数
        """
        self.last_error = str(error)
        error_msg = f"预热错误 (尝试 {attempt + 1}/{self.max_retries + 1}): {str(error)}"
        
        self.logger.error(error_msg)
        
        if self.exception_handler:
            self.exception_handler.handle_exception(
                error, "ModelWarmupThread._execute_warmup_phases",
                {'attempt': attempt, 'max_retries': self.max_retries}
            )
        
        # 发射错误信号
        self.error_occurred.emit(error_msg)
    
    def _handle_critical_error(self, error: Exception, context: str) -> None:
        """处理严重错误
        
        Args:
            error: 异常对象
            context: 错误上下文
        """
        self.last_error = str(error)
        error_msg = f"{context}: {str(error)}"
        
        self.logger.error(error_msg)
        
        if self.exception_handler:
            self.exception_handler.handle_exception(error, context)
        
        # 发射错误信号
        self.error_occurred.emit(error_msg)
        self.warmup_failed.emit(error_msg)
    
    def get_warmup_status(self) -> Dict[str, Any]:
        """获取预热状态信息
        
        Returns:
            Dict[str, Any]: 预热状态信息
        """
        return {
            'is_warming_up': self.is_warming_up,
            'should_stop': self.should_stop,
            'current_retry': self.current_retry,
            'max_retries': self.max_retries,
            'warmup_start_time': self.warmup_start_time,
            'warmup_duration': self.warmup_duration,
            'last_error': self.last_error,
            'thread_running': self.isRunning(),
            'thread_finished': self.isFinished()
        }
    
    def is_warmup_active(self) -> bool:
        """检查预热是否正在进行
        
        Returns:
            bool: 预热是否正在进行
        """
        return self.is_warming_up and not self.should_stop
    
    def get_retry_info(self) -> Dict[str, Any]:
        """获取重试信息
        
        Returns:
            Dict[str, Any]: 重试信息
        """
        return {
            'current_retry': self.current_retry,
            'max_retries': self.max_retries,
            'retry_delay': self.retry_delay,
            'has_retries_left': self.current_retry < self.max_retries
        }