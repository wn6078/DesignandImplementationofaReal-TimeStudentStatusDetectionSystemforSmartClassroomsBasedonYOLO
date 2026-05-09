"""
统一错误处理机制

提供统一的错误处理、日志记录和用户提示功能。
"""

import logging
from typing import Optional, Callable, Dict, Any
from enum import Enum
from PyQt5.QtWidgets import QMessageBox, QWidget

logger = logging.getLogger(__name__)


class ErrorLevel(Enum):
    """错误级别"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ErrorHandler:
    """统一错误处理器
    
    提供以下功能：
    - 统一的错误处理
    - 清晰的用户提示
    - 详细的错误日志
    - 错误恢复建议
    """
    
    # 错误消息映射
    ERROR_MESSAGES = {
        'data_load_failed': {
            'title': '数据加载失败',
            'message': '无法加载数据，请检查数据源或网络连接',
            'level': ErrorLevel.ERROR
        },
        'data_save_failed': {
            'title': '数据保存失败',
            'message': '无法保存数据，请检查文件权限或磁盘空间',
            'level': ErrorLevel.ERROR
        },
        'export_failed': {
            'title': '导出失败',
            'message': '无法导出数据，请检查文件路径和权限',
            'level': ErrorLevel.ERROR
        },
        'settings_invalid': {
            'title': '设置验证失败',
            'message': '输入的设置值无效，请检查并重新输入',
            'level': ErrorLevel.WARNING
        },
        'video_error': {
            'title': '视频错误',
            'message': '无法打开视频文件或摄像头，请检查设备或文件',
            'level': ErrorLevel.ERROR
        },
        'detection_error': {
            'title': '检测错误',
            'message': '检测模块出错，请重启应用或检查模型文件',
            'level': ErrorLevel.ERROR
        },
        'network_error': {
            'title': '网络错误',
            'message': '网络连接失败，请检查网络设置',
            'level': ErrorLevel.ERROR
        },
        'unknown_error': {
            'title': '未知错误',
            'message': '发生未知错误，请查看日志获取详细信息',
            'level': ErrorLevel.CRITICAL
        }
    }
    
    def __init__(self, parent: Optional[QWidget] = None):
        """初始化错误处理器
        
        Args:
            parent: 父窗口（用于显示对话框）
        """
        self._parent = parent
        self._error_callbacks: Dict[str, Callable] = {}
    
    def register_error_callback(self, error_type: str, callback: Callable):
        """注册错误回调函数
        
        Args:
            error_type: 错误类型
            callback: 回调函数
        """
        self._error_callbacks[error_type] = callback
        logger.debug(f"已注册错误回调: {error_type}")
    
    def handle_error(self, error_type: str, exception: Optional[Exception] = None,
                    details: Optional[str] = None, show_dialog: bool = True) -> bool:
        """处理错误
        
        Args:
            error_type: 错误类型（使用ERROR_MESSAGES中的键）
            exception: 异常对象
            details: 详细信息
            show_dialog: 是否显示对话框
            
        Returns:
            True 如果错误被处理，False 否则
        """
        # 获取错误信息
        error_info = self.ERROR_MESSAGES.get(error_type, self.ERROR_MESSAGES['unknown_error'])
        title = error_info['title']
        message = error_info['message']
        level = error_info['level']
        
        # 构建完整的错误消息
        full_message = message
        if details:
            full_message += f"\n\n详情: {details}"
        if exception:
            full_message += f"\n\n异常: {str(exception)}"
        
        # 记录日志
        self._log_error(level, title, full_message, exception)
        
        # 显示用户提示
        if show_dialog and self._parent:
            self._show_error_dialog(title, message, level)
        
        # 调用注册的回调函数
        if error_type in self._error_callbacks:
            try:
                self._error_callbacks[error_type](exception, details)
            except Exception as e:
                logger.error(f"执行错误回调失败: {str(e)}")
        
        return True
    
    def _log_error(self, level: ErrorLevel, title: str, message: str,
                   exception: Optional[Exception] = None):
        """记录错误日志
        
        Args:
            level: 错误级别
            title: 错误标题
            message: 错误消息
            exception: 异常对象
        """
        log_message = f"{title}: {message}"
        
        if level == ErrorLevel.INFO:
            logger.info(log_message)
        elif level == ErrorLevel.WARNING:
            logger.warning(log_message)
        elif level == ErrorLevel.ERROR:
            logger.error(log_message, exc_info=exception)
        elif level == ErrorLevel.CRITICAL:
            logger.critical(log_message, exc_info=exception)
    
    def _show_error_dialog(self, title: str, message: str, level: ErrorLevel):
        """显示错误对话框
        
        Args:
            title: 对话框标题
            message: 对话框消息
            level: 错误级别
        """
        if level == ErrorLevel.INFO:
            QMessageBox.information(self._parent, title, message)
        elif level == ErrorLevel.WARNING:
            QMessageBox.warning(self._parent, title, message)
        elif level in [ErrorLevel.ERROR, ErrorLevel.CRITICAL]:
            QMessageBox.critical(self._parent, title, message)
    
    @staticmethod
    def get_error_message(error_type: str) -> Dict[str, Any]:
        """获取错误消息
        
        Args:
            error_type: 错误类型
            
        Returns:
            错误信息字典
        """
        return ErrorHandler.ERROR_MESSAGES.get(error_type, ErrorHandler.ERROR_MESSAGES['unknown_error'])


# 全局错误处理器实例
_global_error_handler: Optional[ErrorHandler] = None


def initialize_error_handler(parent: Optional[QWidget] = None):
    """初始化全局错误处理器
    
    Args:
        parent: 父窗口
    """
    global _global_error_handler
    _global_error_handler = ErrorHandler(parent)
    logger.info("全局错误处理器已初始化")


def get_error_handler() -> ErrorHandler:
    """获取全局错误处理器
    
    Returns:
        全局错误处理器实例
    """
    global _global_error_handler
    if _global_error_handler is None:
        _global_error_handler = ErrorHandler()
    return _global_error_handler
