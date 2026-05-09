# -*- coding: utf-8 -*-
"""
线程管理器模块

提供统一的线程生命周期管理和线程间通信机制。
需求 1.1: 将计算密集型任务从UI线程分离
需求 6.1: 使用Qt信号槽机制进行线程安全通信
需求 6.2: 使用适当的同步机制确保数据一致性
"""

import logging
from typing import Optional, Dict, Any
from PyQt5.QtCore import QObject, pyqtSignal, QThread
from PyQt5.QtWidgets import QApplication

from utils.exception_handler import ExceptionHandler
from utils.exceptions import AnalysisSystemException
from core.memory_manager import MemoryManager
from core.thread_synchronization import ThreadSynchronizationManager


class ThreadManager(QObject):
    """线程管理器
    
    负责管理所有工作线程的生命周期和通信。
    实现需求 1.1: 将计算密集型任务从UI线程分离
    实现需求 6.1: 使用Qt信号槽机制进行线程安全通信
    """
    
    # 信号定义 - 用于线程状态通知
    thread_started = pyqtSignal(str)  # 线程启动信号
    thread_finished = pyqtSignal(str)  # 线程完成信号
    thread_error = pyqtSignal(str, str)  # 线程错误信号 (thread_name, error_message)
    all_threads_stopped = pyqtSignal()  # 所有线程停止信号
    
    def __init__(self, exception_handler: Optional[ExceptionHandler] = None,
                 memory_manager: Optional[MemoryManager] = None):
        """初始化线程管理器
        
        Args:
            exception_handler: 异常处理器实例，用于统一异常处理
            memory_manager: 内存管理器实例，用于统一内存管理
        """
        super().__init__()
        
        # 线程存储
        self.video_thread: Optional['VideoProcessingThread'] = None
        self.db_thread: Optional['DatabaseThread'] = None
        self.warmup_thread: Optional['ModelWarmupThread'] = None
        
        # 异常处理和内存管理
        self.exception_handler = exception_handler
        self.memory_manager = memory_manager or MemoryManager()
        self.logger = logging.getLogger(__name__)
        
        # 线程同步管理器
        self.sync_manager = ThreadSynchronizationManager(exception_handler)
        
        # 使用线程安全的数据结构替代原有的字典
        self.active_threads = self.sync_manager.shared_resources
        self.thread_states = self.sync_manager.thread_states
        
        # 应用程序引用（用于线程清理）
        self.app = QApplication.instance()
        
        # 连接内存管理器信号
        self._connect_memory_manager_signals()
        
        # 连接同步管理器信号
        self._connect_sync_manager_signals()
        
    def start_video_processing(self, video_path: str, model_manager: 'ModelManager') -> bool:
        """启动视频处理线程
        
        需求 1.1: 将视频帧处理任务移至工作线程
        
        Args:
            video_path: 视频文件路径
            model_manager: 模型管理器实例
            
        Returns:
            bool: 启动是否成功
        """
        try:
            # 如果已有视频处理线程在运行，先停止
            if self.video_thread and self.video_thread.isRunning():
                self.stop_video_processing()
                
            # 延迟导入避免循环依赖
            from core.video_processing_thread import VideoProcessingThread
            
            # 创建新的视频处理线程
            self.video_thread = VideoProcessingThread(
                model_manager, 
                self.exception_handler,
                self.memory_manager
            )
            self.video_thread.set_video_path(video_path)
            
            # 连接信号
            self._connect_video_thread_signals()
            
            # 启动线程
            self.video_thread.start()
            
            # 使用同步管理器更新状态
            with self.sync_manager.synchronized('thread_state_update'):
                self.active_threads.set('video', self.video_thread)
                self.sync_manager.register_thread('video', self.video_thread)
                self.sync_manager.update_thread_status('video', 'running')
            
            # 发射启动信号
            self.thread_started.emit('video')
            
            self.logger.info(f"视频处理线程已启动: {video_path}")
            return True
            
        except Exception as e:
            error_msg = f"启动视频处理线程失败: {str(e)}"
            self.logger.error(error_msg)
            
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ThreadManager.start_video_processing",
                    {'video_path': video_path}
                )
            
            self.thread_error.emit('video', error_msg)
            return False
    
    def stop_video_processing(self) -> bool:
        """停止视频处理线程
        
        Returns:
            bool: 停止是否成功
        """
        try:
            if not self.video_thread or not self.video_thread.isRunning():
                return True
                
            # 请求线程停止
            self.video_thread.stop_processing()
            
            # 等待线程结束（最多等待3秒）
            if self.video_thread.wait(3000):
                self.logger.info("视频处理线程已正常停止")
            else:
                # 强制终止
                self.video_thread.terminate()
                self.video_thread.wait(1000)
                self.logger.warning("视频处理线程被强制终止")
            
            # 清理状态
            self._cleanup_video_thread()
            return True
            
        except Exception as e:
            error_msg = f"停止视频处理线程失败: {str(e)}"
            self.logger.error(error_msg)
            
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ThreadManager.stop_video_processing"
                )
            
            return False
    
    def start_database_thread(self, db_path: str) -> bool:
        """启动数据库线程
        
        Args:
            db_path: 数据库文件路径
            
        Returns:
            bool: 启动是否成功
        """
        try:
            # 如果已有数据库线程在运行，先停止
            if self.db_thread and self.db_thread.isRunning():
                self.stop_database_thread()
                
            # 延迟导入避免循环依赖
            from data.database_thread import DatabaseThread
            
            # 创建新的数据库线程
            self.db_thread = DatabaseThread(db_path)
            
            # 连接信号
            self._connect_database_thread_signals()
            
            # 启动线程
            self.db_thread.start()
            
            # 使用同步管理器更新状态
            with self.sync_manager.synchronized('thread_state_update'):
                self.active_threads.set('database', self.db_thread)
                self.sync_manager.register_thread('database', self.db_thread)
                self.sync_manager.update_thread_status('database', 'running')
            
            # 发射启动信号
            self.thread_started.emit('database')
            
            self.logger.info(f"数据库线程已启动: {db_path}")
            return True
            
        except Exception as e:
            error_msg = f"启动数据库线程失败: {str(e)}"
            self.logger.error(error_msg)
            
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ThreadManager.start_database_thread",
                    {'db_path': db_path}
                )
            
            self.thread_error.emit('database', error_msg)
            return False
    
    def stop_database_thread(self) -> bool:
        """停止数据库线程
        
        Returns:
            bool: 停止是否成功
        """
        try:
            if not self.db_thread or not self.db_thread.isRunning():
                return True
                
            # 请求线程停止
            self.db_thread.stop_processing()
            
            # 等待线程结束
            if self.db_thread.wait(5000):  # 数据库操作可能需要更长时间
                self.logger.info("数据库线程已正常停止")
            else:
                self.db_thread.terminate()
                self.db_thread.wait(1000)
                self.logger.warning("数据库线程被强制终止")
            
            # 清理状态
            self._cleanup_database_thread()
            return True
            
        except Exception as e:
            error_msg = f"停止数据库线程失败: {str(e)}"
            self.logger.error(error_msg)
            
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ThreadManager.stop_database_thread"
                )
            
            return False
    
    def start_model_warmup(self, model_manager: 'ModelManager') -> bool:
        """启动模型预热线程
        
        需求 3.2: 在后台线程中执行预热操作
        
        Args:
            model_manager: 模型管理器实例
            
        Returns:
            bool: 启动是否成功
        """
        try:
            # 如果已有预热线程在运行，先停止
            if self.warmup_thread and self.warmup_thread.isRunning():
                self.stop_model_warmup()
                
            # 延迟导入避免循环依赖
            from core.model_warmup_thread import ModelWarmupThread
            
            # 创建新的预热线程
            self.warmup_thread = ModelWarmupThread(model_manager)
            
            # 连接信号
            self._connect_warmup_thread_signals()
            
            # 启动线程
            self.warmup_thread.start()
            
            # 使用同步管理器更新状态
            with self.sync_manager.synchronized('thread_state_update'):
                self.active_threads.set('warmup', self.warmup_thread)
                self.sync_manager.register_thread('warmup', self.warmup_thread)
                self.sync_manager.update_thread_status('warmup', 'running')
            
            # 发射启动信号
            self.thread_started.emit('warmup')
            
            self.logger.info("模型预热线程已启动")
            return True
            
        except Exception as e:
            error_msg = f"启动模型预热线程失败: {str(e)}"
            self.logger.error(error_msg)
            
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ThreadManager.start_model_warmup"
                )
            
            self.thread_error.emit('warmup', error_msg)
            return False
    
    def stop_model_warmup(self) -> bool:
        """停止模型预热线程
        
        Returns:
            bool: 停止是否成功
        """
        try:
            if not self.warmup_thread or not self.warmup_thread.isRunning():
                return True
                
            # 请求线程停止
            self.warmup_thread.stop_warmup()
            
            # 等待线程结束
            if self.warmup_thread.wait(3000):
                self.logger.info("模型预热线程已正常停止")
            else:
                self.warmup_thread.terminate()
                self.warmup_thread.wait(1000)
                self.logger.warning("模型预热线程被强制终止")
            
            # 清理状态
            self._cleanup_warmup_thread()
            return True
            
        except Exception as e:
            error_msg = f"停止模型预热线程失败: {str(e)}"
            self.logger.error(error_msg)
            
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ThreadManager.stop_model_warmup"
                )
            
            return False
    
    def cleanup_all_threads(self) -> None:
        """清理所有线程
        
        需求 6.2: 确保线程安全的资源清理
        """
        try:
            self.logger.info("开始清理所有线程...")
            
            # 停止所有线程
            threads_to_stop = [
                ('video', self.stop_video_processing),
                ('database', self.stop_database_thread),
                ('warmup', self.stop_model_warmup)
            ]
            
            for thread_name, stop_func in threads_to_stop:
                if self.active_threads.get(thread_name) is not None:
                    self.logger.info(f"停止 {thread_name} 线程...")
                    stop_func()
            
            # 使用同步管理器清理状态
            with self.sync_manager.synchronized('thread_cleanup'):
                self.active_threads.clear()
                # 清理同步管理器
                self.sync_manager.cleanup()
            
            # 发射所有线程停止信号
            self.all_threads_stopped.emit()
            
            self.logger.info("所有线程已清理完成")
            
        except Exception as e:
            error_msg = f"清理线程时发生错误: {str(e)}"
            self.logger.error(error_msg)
            
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ThreadManager.cleanup_all_threads"
                )
    
    def get_thread_status(self) -> Dict[str, Any]:
        """获取所有线程状态
        
        Returns:
            Dict[str, Any]: 线程状态信息
        """
        # 使用同步管理器获取状态
        sync_status = self.sync_manager.get_synchronization_stats()
        
        status = {
            'active_threads': list(self.active_threads.keys()),
            'thread_states': sync_status['thread_states'],
            'thread_details': {},
            'synchronization_stats': sync_status
        }
        
        # 添加详细状态信息
        for name in self.active_threads.keys():
            thread = self.active_threads.get(name)
            if thread:
                status['thread_details'][name] = {
                    'is_running': thread.isRunning(),
                    'is_finished': thread.isFinished(),
                    'priority': thread.priority()
                }
        
        return status
    
    def is_any_thread_running(self) -> bool:
        """检查是否有任何线程在运行
        
        Returns:
            bool: 是否有线程在运行
        """
        for thread_name in self.active_threads.keys():
            thread = self.active_threads.get(thread_name)
            if thread and thread.isRunning():
                return True
        return False
    
    def _connect_video_thread_signals(self) -> None:
        """连接视频处理线程信号"""
        if self.video_thread:
            self.video_thread.finished.connect(
                lambda: self._on_thread_finished('video')
            )
            self.video_thread.error_occurred.connect(
                lambda msg: self._on_thread_error('video', msg)
            )
    
    def _connect_database_thread_signals(self) -> None:
        """连接数据库线程信号"""
        if self.db_thread:
            self.db_thread.finished.connect(
                lambda: self._on_thread_finished('database')
            )
            self.db_thread.error_occurred.connect(
                lambda msg: self._on_thread_error('database', msg)
            )
    
    def _connect_warmup_thread_signals(self) -> None:
        """连接预热线程信号"""
        if self.warmup_thread:
            self.warmup_thread.finished.connect(
                lambda: self._on_thread_finished('warmup')
            )
            self.warmup_thread.error_occurred.connect(
                lambda msg: self._on_thread_error('warmup', msg)
            )
    
    def _on_thread_finished(self, thread_name: str) -> None:
        """处理线程完成事件
        
        Args:
            thread_name: 线程名称
        """
        with self.sync_manager.synchronized('thread_state_update'):
            self.sync_manager.update_thread_status(thread_name, 'stopped')
        
        self.thread_finished.emit(thread_name)
        self.logger.info(f"{thread_name} 线程已完成")
    
    def _on_thread_error(self, thread_name: str, error_message: str) -> None:
        """处理线程错误事件
        
        Args:
            thread_name: 线程名称
            error_message: 错误消息
        """
        with self.sync_manager.synchronized('thread_state_update'):
            self.sync_manager.update_thread_status(
                thread_name, 'error', 
                {'error_message': error_message}
            )
        
        self.thread_error.emit(thread_name, error_message)
        self.logger.error(f"{thread_name} 线程发生错误: {error_message}")
    
    def _cleanup_video_thread(self) -> None:
        """清理视频处理线程"""
        with self.sync_manager.synchronized('thread_cleanup'):
            self.active_threads.delete('video')
            self.sync_manager.unregister_thread('video')
        self.video_thread = None
    
    def _cleanup_database_thread(self) -> None:
        """清理数据库线程"""
        with self.sync_manager.synchronized('thread_cleanup'):
            self.active_threads.delete('database')
            self.sync_manager.unregister_thread('database')
        self.db_thread = None
    
    def _cleanup_warmup_thread(self) -> None:
        """清理预热线程"""
        with self.sync_manager.synchronized('thread_cleanup'):
            self.active_threads.delete('warmup')
            self.sync_manager.unregister_thread('warmup')
        self.warmup_thread = None
    
    def _connect_memory_manager_signals(self) -> None:
        """连接内存管理器信号"""
        if self.memory_manager:
            self.memory_manager.memory_warning.connect(self._on_memory_warning)
            self.memory_manager.cache_cleared.connect(self._on_cache_cleared)
            self.memory_manager.gc_triggered.connect(self._on_gc_triggered)
    
    def _connect_sync_manager_signals(self) -> None:
        """连接同步管理器信号"""
        if self.sync_manager and self.sync_manager.communication_monitor:
            self.sync_manager.communication_monitor.communication_error.connect(
                self._on_communication_error
            )
            self.sync_manager.communication_monitor.communication_timeout.connect(
                self._on_communication_timeout
            )
            self.sync_manager.communication_monitor.communication_recovered.connect(
                self._on_communication_recovered
            )
    
    def _on_memory_warning(self, memory_mb: float) -> None:
        """处理内存警告
        
        Args:
            memory_mb: 当前内存使用量(MB)
        """
        self.logger.warning(f"内存使用警告: {memory_mb:.1f}MB")
        
        # 可以在这里实现额外的内存管理策略
        # 例如暂停某些非关键线程、清理缓存等
    
    def _on_cache_cleared(self, cleared_count: int) -> None:
        """处理缓存清理事件
        
        Args:
            cleared_count: 清理的缓存项目数
        """
        self.logger.info(f"内存缓存已清理: {cleared_count} 个项目")
    
    def _on_gc_triggered(self, reason: str) -> None:
        """处理垃圾回收触发事件
        
        Args:
            reason: 触发原因
        """
        self.logger.info(f"垃圾回收已触发: {reason}")
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """获取内存统计信息
        
        Returns:
            Dict[str, Any]: 内存统计数据
        """
        if not self.memory_manager:
            return {}
        
        return self.memory_manager.get_memory_usage()
    
    def force_memory_cleanup(self) -> Dict[str, int]:
        """强制内存清理
        
        Returns:
            Dict[str, int]: 清理统计信息
        """
        if not self.memory_manager:
            return {}
        
        return self.memory_manager.force_cleanup()
    
    def _on_communication_error(self, thread_name: str, error_message: str) -> None:
        """处理线程通信错误
        
        Args:
            thread_name: 线程名称
            error_message: 错误消息
        """
        self.logger.error(f"线程通信错误 [{thread_name}]: {error_message}")
        
        # 发射线程错误信号
        self.thread_error.emit(thread_name, f"通信错误: {error_message}")
    
    def _on_communication_timeout(self, thread_name: str, timeout_duration: float) -> None:
        """处理线程通信超时
        
        Args:
            thread_name: 线程名称
            timeout_duration: 超时时长
        """
        self.logger.warning(f"线程通信超时 [{thread_name}]: {timeout_duration:.1f}秒")
        
        # 可以在这里实现超时处理策略，比如重启线程
    
    def _on_communication_recovered(self, thread_name: str) -> None:
        """处理线程通信恢复
        
        Args:
            thread_name: 线程名称
        """
        self.logger.info(f"线程通信已恢复 [{thread_name}]")
    
    def get_synchronization_manager(self) -> ThreadSynchronizationManager:
        """获取同步管理器实例
        
        Returns:
            ThreadSynchronizationManager: 同步管理器
        """
        return self.sync_manager