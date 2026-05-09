# -*- coding: utf-8 -*-
"""
线程同步模块

提供线程同步和安全机制，确保多线程环境下的数据一致性。
需求 6.2: 使用适当的同步机制确保数据一致性
需求 6.4: 使用线程安全的方法进行线程控制
需求 6.5: 检测并处理线程间通信异常
"""

import threading
import time
import logging
from typing import Dict, Any, Optional, Callable, List
from contextlib import contextmanager
from PyQt5.QtCore import QObject, pyqtSignal, QMutex, QMutexLocker

from utils.exceptions import ThreadCommunicationError, AnalysisSystemException
from utils.exception_handler import ExceptionHandler


class ThreadSafeDict:
    """线程安全的字典实现
    
    使用读写锁保护字典操作，支持多读单写。
    """
    
    def __init__(self):
        self._data: Dict[str, Any] = {}
        self._lock = threading.RLock()  # 可重入锁
        self._readers = 0
        self._writers = 0
        self._read_ready = threading.Condition(self._lock)
        self._write_ready = threading.Condition(self._lock)
    
    @contextmanager
    def _read_lock(self):
        """获取读锁"""
        with self._lock:
            while self._writers > 0:
                self._read_ready.wait()
            self._readers += 1
        try:
            yield
        finally:
            with self._lock:
                self._readers -= 1
                if self._readers == 0:
                    self._write_ready.notify_all()
    
    @contextmanager
    def _write_lock(self):
        """获取写锁"""
        with self._lock:
            while self._writers > 0 or self._readers > 0:
                self._write_ready.wait()
            self._writers += 1
        try:
            yield
        finally:
            with self._lock:
                self._writers -= 1
                self._read_ready.notify_all()
                self._write_ready.notify_all()
    
    def get(self, key: str, default=None) -> Any:
        """线程安全的获取操作"""
        with self._read_lock():
            return self._data.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """线程安全的设置操作"""
        with self._write_lock():
            self._data[key] = value
    
    def update(self, other: Dict[str, Any]) -> None:
        """线程安全的批量更新操作"""
        with self._write_lock():
            self._data.update(other)
    
    def delete(self, key: str) -> bool:
        """线程安全的删除操作"""
        with self._write_lock():
            if key in self._data:
                del self._data[key]
                return True
            return False
    
    def clear(self) -> None:
        """线程安全的清空操作"""
        with self._write_lock():
            self._data.clear()
    
    def keys(self) -> List[str]:
        """线程安全的获取键列表"""
        with self._read_lock():
            return list(self._data.keys())
    
    def values(self) -> List[Any]:
        """线程安全的获取值列表"""
        with self._read_lock():
            return list(self._data.values())
    
    def items(self) -> List[tuple]:
        """线程安全的获取键值对列表"""
        with self._read_lock():
            return list(self._data.items())
    
    def copy(self) -> Dict[str, Any]:
        """线程安全的复制操作"""
        with self._read_lock():
            return self._data.copy()
    
    def __contains__(self, key: str) -> bool:
        """线程安全的包含检查"""
        with self._read_lock():
            return key in self._data
    
    def __len__(self) -> int:
        """线程安全的长度获取"""
        with self._read_lock():
            return len(self._data)


class ThreadSafeConfigManager:
    """线程安全的配置管理器
    
    需求 6.2: 实现线程安全的配置管理
    """
    
    def __init__(self, config_manager):
        """初始化线程安全配置管理器
        
        Args:
            config_manager: 原始配置管理器实例
        """
        self._config_manager = config_manager
        self._lock = threading.RLock()
        self._cached_config = ThreadSafeDict()
        self._last_load_time = 0
        self._cache_timeout = 30  # 缓存超时时间（秒）
        
        # 初始加载配置
        self._reload_config()
    
    def get(self, key_path: str, default=None) -> Any:
        """线程安全的配置获取
        
        Args:
            key_path: 配置路径
            default: 默认值
            
        Returns:
            配置值或默认值
        """
        with self._lock:
            # 检查缓存是否过期
            current_time = time.time()
            if current_time - self._last_load_time > self._cache_timeout:
                self._reload_config()
            
            return self._cached_config.get(key_path, default)
    
    def set(self, key_path: str, value: Any) -> None:
        """线程安全的配置设置
        
        Args:
            key_path: 配置路径
            value: 配置值
        """
        with self._lock:
            # 更新原始配置管理器
            self._config_manager.set(key_path, value)
            
            # 更新缓存
            self._cached_config.set(key_path, value)
    
    def save_config(self) -> None:
        """线程安全的配置保存"""
        with self._lock:
            self._config_manager.save_config()
    
    def reload_config(self) -> None:
        """线程安全的配置重新加载"""
        with self._lock:
            self._reload_config()
    
    def _reload_config(self) -> None:
        """内部配置重新加载方法"""
        try:
            config_data = self._config_manager.load_config()
            
            # 清空缓存并重新填充
            self._cached_config.clear()
            self._flatten_config(config_data, "")
            
            self._last_load_time = time.time()
            
        except Exception as e:
            logging.getLogger(__name__).error(f"重新加载配置失败: {str(e)}")
    
    def _flatten_config(self, config: Dict[str, Any], prefix: str) -> None:
        """将嵌套配置展平为点分隔的键路径"""
        for key, value in config.items():
            full_key = f"{prefix}.{key}" if prefix else key
            
            if isinstance(value, dict):
                self._flatten_config(value, full_key)
            else:
                self._cached_config.set(full_key, value)


class ThreadCommunicationMonitor(QObject):
    """线程通信监控器
    
    需求 6.5: 检测并处理线程间通信异常
    """
    
    # 信号定义
    communication_error = pyqtSignal(str, str)  # 线程名称, 错误信息
    communication_timeout = pyqtSignal(str, float)  # 线程名称, 超时时间
    communication_recovered = pyqtSignal(str)  # 线程名称
    
    def __init__(self, exception_handler: Optional[ExceptionHandler] = None):
        """初始化线程通信监控器
        
        Args:
            exception_handler: 异常处理器实例
        """
        super().__init__()
        
        self.exception_handler = exception_handler
        self.logger = logging.getLogger(__name__)
        
        # 通信状态跟踪
        self._communication_states = ThreadSafeDict()
        self._last_communication_times = ThreadSafeDict()
        self._error_counts = ThreadSafeDict()
        
        # 监控配置
        self.timeout_threshold = 5.0  # 通信超时阈值（秒）
        self.max_error_count = 3  # 最大错误次数
        self.recovery_timeout = 10.0  # 恢复超时时间（秒）
        
        # 监控线程
        self._monitor_thread = None
        self._monitoring = False
        self._monitor_lock = threading.Lock()
    
    def register_thread(self, thread_name: str) -> None:
        """注册需要监控的线程
        
        Args:
            thread_name: 线程名称
        """
        current_time = time.time()
        self._communication_states.set(thread_name, 'active')
        self._last_communication_times.set(thread_name, current_time)
        self._error_counts.set(thread_name, 0)
        
        self.logger.info(f"注册线程通信监控: {thread_name}")
    
    def unregister_thread(self, thread_name: str) -> None:
        """取消注册线程
        
        Args:
            thread_name: 线程名称
        """
        self._communication_states.delete(thread_name)
        self._last_communication_times.delete(thread_name)
        self._error_counts.delete(thread_name)
        
        self.logger.info(f"取消注册线程通信监控: {thread_name}")
    
    def record_communication(self, thread_name: str, success: bool = True, 
                           error_message: str = None) -> None:
        """记录线程通信事件
        
        Args:
            thread_name: 线程名称
            success: 通信是否成功
            error_message: 错误信息（如果失败）
        """
        current_time = time.time()
        
        if success:
            # 成功通信
            self._communication_states.set(thread_name, 'active')
            self._last_communication_times.set(thread_name, current_time)
            
            # 重置错误计数
            error_count = self._error_counts.get(thread_name, 0)
            if error_count > 0:
                self._error_counts.set(thread_name, 0)
                self.communication_recovered.emit(thread_name)
                self.logger.info(f"线程通信已恢复: {thread_name}")
        else:
            # 通信失败
            error_count = self._error_counts.get(thread_name, 0) + 1
            self._error_counts.set(thread_name, error_count)
            
            if error_count >= self.max_error_count:
                self._communication_states.set(thread_name, 'error')
            
            # 发射错误信号
            self.communication_error.emit(thread_name, error_message or "未知通信错误")
            
            # 记录异常
            if self.exception_handler and error_message:
                comm_error = ThreadCommunicationError(
                    f"线程 {thread_name} 通信失败: {error_message}",
                    thread_name=thread_name,
                    error_count=error_count,
                    context={'timestamp': current_time}
                )
                self.exception_handler.handle_exception(
                    comm_error, "ThreadCommunicationMonitor.record_communication"
                )
            
            self.logger.error(f"线程通信错误 [{thread_name}] (第{error_count}次): {error_message}")
    
    def start_monitoring(self) -> None:
        """启动通信监控"""
        with self._monitor_lock:
            if self._monitoring:
                return
            
            self._monitoring = True
            self._monitor_thread = threading.Thread(
                target=self._monitor_loop,
                name="ThreadCommunicationMonitor",
                daemon=True
            )
            self._monitor_thread.start()
            
            self.logger.info("线程通信监控已启动")
    
    def stop_monitoring(self) -> None:
        """停止通信监控"""
        with self._monitor_lock:
            if not self._monitoring:
                return
            
            self._monitoring = False
            
            if self._monitor_thread and self._monitor_thread.is_alive():
                self._monitor_thread.join(timeout=2.0)
            
            self.logger.info("线程通信监控已停止")
    
    def _monitor_loop(self) -> None:
        """监控循环"""
        while self._monitoring:
            try:
                current_time = time.time()
                
                # 检查所有注册的线程
                for thread_name in self._communication_states.keys():
                    last_comm_time = self._last_communication_times.get(thread_name, 0)
                    time_since_last_comm = current_time - last_comm_time
                    
                    # 检查通信超时
                    if time_since_last_comm > self.timeout_threshold:
                        state = self._communication_states.get(thread_name, 'unknown')
                        
                        if state == 'active':
                            # 标记为超时状态
                            self._communication_states.set(thread_name, 'timeout')
                            self.communication_timeout.emit(thread_name, time_since_last_comm)
                            self.logger.warning(f"线程通信超时: {thread_name} ({time_since_last_comm:.1f}s)")
                        
                        # 检查是否需要标记为错误状态
                        if time_since_last_comm > self.recovery_timeout:
                            if state != 'error':
                                self._communication_states.set(thread_name, 'error')
                                error_msg = f"线程通信长时间无响应 ({time_since_last_comm:.1f}s)"
                                self.communication_error.emit(thread_name, error_msg)
                                self.logger.error(f"线程通信错误: {thread_name} - {error_msg}")
                
                # 休眠一段时间再检查
                time.sleep(1.0)
                
            except Exception as e:
                self.logger.error(f"通信监控循环出错: {str(e)}")
                time.sleep(1.0)
    
    def get_communication_status(self) -> Dict[str, Any]:
        """获取通信状态信息
        
        Returns:
            Dict[str, Any]: 通信状态字典
        """
        current_time = time.time()
        status = {}
        
        for thread_name in self._communication_states.keys():
            state = self._communication_states.get(thread_name, 'unknown')
            last_comm_time = self._last_communication_times.get(thread_name, 0)
            error_count = self._error_counts.get(thread_name, 0)
            
            status[thread_name] = {
                'state': state,
                'last_communication': last_comm_time,
                'time_since_last_comm': current_time - last_comm_time,
                'error_count': error_count,
                'is_healthy': state == 'active' and error_count == 0
            }
        
        return status


class ThreadSynchronizationManager:
    """线程同步管理器
    
    统一管理所有线程同步机制。
    需求 6.2: 使用适当的同步机制确保数据一致性
    需求 6.4: 使用线程安全的方法进行线程控制
    """
    
    def __init__(self, exception_handler: Optional[ExceptionHandler] = None):
        """初始化线程同步管理器
        
        Args:
            exception_handler: 异常处理器实例
        """
        self.exception_handler = exception_handler
        self.logger = logging.getLogger(__name__)
        
        # 线程安全数据结构
        self.thread_states = ThreadSafeDict()
        self.shared_resources = ThreadSafeDict()
        
        # 线程通信监控
        self.communication_monitor = ThreadCommunicationMonitor(exception_handler)
        
        # 线程安全配置管理器
        self.safe_config_manager = None
        
        # 同步锁集合
        self._locks: Dict[str, threading.Lock] = {}
        self._locks_lock = threading.Lock()
        
        # 启动通信监控
        self.communication_monitor.start_monitoring()
    
    def get_lock(self, lock_name: str) -> threading.Lock:
        """获取命名锁
        
        Args:
            lock_name: 锁名称
            
        Returns:
            threading.Lock: 锁对象
        """
        with self._locks_lock:
            if lock_name not in self._locks:
                self._locks[lock_name] = threading.Lock()
            return self._locks[lock_name]
    
    def create_safe_config_manager(self, config_manager) -> ThreadSafeConfigManager:
        """创建线程安全的配置管理器
        
        Args:
            config_manager: 原始配置管理器
            
        Returns:
            ThreadSafeConfigManager: 线程安全配置管理器
        """
        self.safe_config_manager = ThreadSafeConfigManager(config_manager)
        return self.safe_config_manager
    
    def register_thread(self, thread_name: str, thread_obj: Any = None) -> None:
        """注册线程
        
        Args:
            thread_name: 线程名称
            thread_obj: 线程对象（可选）
        """
        self.thread_states.set(thread_name, {
            'status': 'registered',
            'thread_obj': thread_obj,
            'register_time': time.time()
        })
        
        # 注册到通信监控
        self.communication_monitor.register_thread(thread_name)
        
        self.logger.info(f"线程已注册: {thread_name}")
    
    def unregister_thread(self, thread_name: str) -> None:
        """取消注册线程
        
        Args:
            thread_name: 线程名称
        """
        self.thread_states.delete(thread_name)
        
        # 从通信监控中移除
        self.communication_monitor.unregister_thread(thread_name)
        
        self.logger.info(f"线程已取消注册: {thread_name}")
    
    def update_thread_status(self, thread_name: str, status: str, 
                           additional_info: Dict[str, Any] = None) -> None:
        """更新线程状态
        
        Args:
            thread_name: 线程名称
            status: 新状态
            additional_info: 附加信息
        """
        current_info = self.thread_states.get(thread_name, {})
        current_info.update({
            'status': status,
            'last_update': time.time()
        })
        
        if additional_info:
            current_info.update(additional_info)
        
        self.thread_states.set(thread_name, current_info)
        
        # 记录通信事件
        success = status not in ['error', 'failed', 'timeout']
        error_msg = additional_info.get('error_message') if additional_info else None
        self.communication_monitor.record_communication(thread_name, success, error_msg)
    
    def get_thread_status(self, thread_name: str) -> Dict[str, Any]:
        """获取线程状态
        
        Args:
            thread_name: 线程名称
            
        Returns:
            Dict[str, Any]: 线程状态信息
        """
        return self.thread_states.get(thread_name, {})
    
    def get_all_thread_status(self) -> Dict[str, Any]:
        """获取所有线程状态
        
        Returns:
            Dict[str, Any]: 所有线程状态
        """
        return self.thread_states.copy()
    
    def set_shared_resource(self, resource_name: str, resource_value: Any) -> None:
        """设置共享资源
        
        Args:
            resource_name: 资源名称
            resource_value: 资源值
        """
        self.shared_resources.set(resource_name, resource_value)
    
    def get_shared_resource(self, resource_name: str, default=None) -> Any:
        """获取共享资源
        
        Args:
            resource_name: 资源名称
            default: 默认值
            
        Returns:
            Any: 资源值
        """
        return self.shared_resources.get(resource_name, default)
    
    def remove_shared_resource(self, resource_name: str) -> bool:
        """移除共享资源
        
        Args:
            resource_name: 资源名称
            
        Returns:
            bool: 是否成功移除
        """
        return self.shared_resources.delete(resource_name)
    
    @contextmanager
    def synchronized(self, lock_name: str):
        """同步上下文管理器
        
        Args:
            lock_name: 锁名称
        """
        lock = self.get_lock(lock_name)
        lock.acquire()
        try:
            yield
        finally:
            lock.release()
    
    def cleanup(self) -> None:
        """清理资源"""
        try:
            # 停止通信监控
            self.communication_monitor.stop_monitoring()
            
            # 清理所有状态
            self.thread_states.clear()
            self.shared_resources.clear()
            
            # 清理锁
            with self._locks_lock:
                self._locks.clear()
            
            self.logger.info("线程同步管理器已清理")
            
        except Exception as e:
            self.logger.error(f"清理线程同步管理器时出错: {str(e)}")
    
    def get_synchronization_stats(self) -> Dict[str, Any]:
        """获取同步统计信息
        
        Returns:
            Dict[str, Any]: 同步统计数据
        """
        return {
            'registered_threads': len(self.thread_states),
            'shared_resources': len(self.shared_resources),
            'active_locks': len(self._locks),
            'communication_status': self.communication_monitor.get_communication_status(),
            'thread_states': self.get_all_thread_status()
        }