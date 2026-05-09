# -*- coding: utf-8 -*-
"""
Apple风格错误对话框

实现简洁、友好的错误提示对话框，避免使用技术术语，提供重试和详情展开功能。

设计参考: .kiro/specs/classroom-ui-redesign/design.md
需求: requirements.md 需求23.1, 23.2, 23.3, 23.4, 23.9
"""

import logging
from typing import Optional, Callable
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QWidget, QGraphicsDropShadowEffect
)
from PyQt5.QtCore import Qt, QPropertyAnimation, QEasingCurve, QSize
from PyQt5.QtGui import QFont, QIcon

from gui.themes.apple_theme_manager import AppleThemeManager
from gui.utils.apple_animations import AppleAnimation


class AppleErrorDialog(QDialog):
    """Apple风格错误对话框
    
    实现简洁、友好的错误提示，特性：
    - 12px圆角
    - 简洁的错误描述（避免技术术语）
    - 重试按钮
    - 可选的详情展开
    - 友好的用户引导
    
    需求: 23.1, 23.2, 23.3, 23.4, 23.9
    """
    
    # 错误类型图标映射
    ERROR_ICONS = {
        'connection': '🔌',
        'file': '📁',
        'permission': '🔒',
        'data': '📊',
        'general': '⚠️'
    }
    
    def __init__(
        self,
        title: str,
        message: str,
        error_type: str = 'general',
        details: Optional[str] = None,
        retry_callback: Optional[Callable] = None,
        parent: Optional[QWidget] = None
    ):
        """初始化Apple错误对话框
        
        Args:
            title: 错误标题（简短、友好）
            message: 错误消息（避免技术术语）
            error_type: 错误类型（'connection', 'file', 'permission', 'data', 'general'）
            details: 技术详情（可选，用于展开显示）
            retry_callback: 重试回调函数（可选）
            parent: 父组件
        """
        super().__init__(parent)
        
        self.logger = logging.getLogger('AppleErrorDialog')
        self._title = title
        self._message = message
        self._error_type = error_type
        self._details = details
        self._retry_callback = retry_callback
        self._theme = AppleThemeManager.get_current_theme()
        
        # 详情展开状态
        self._details_expanded = False
        
        self._setup_ui()
        self._apply_styles()
        
        self.logger.debug(f"错误对话框创建: {title}")
    
    def _setup_ui(self):
        """设置UI结构"""
        # 设置窗口属性
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModal(True)
        self.setFixedWidth(480)
        
        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 内容容器（用于圆角和阴影）
        content_widget = QWidget()
        content_widget.setObjectName("contentWidget")
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(32, 32, 32, 32)
        content_layout.setSpacing(20)
        
        # 图标和标题行
        header_layout = QHBoxLayout()
        header_layout.setSpacing(16)
        
        # 错误图标
        icon_label = QLabel(self.ERROR_ICONS.get(self._error_type, '⚠️'))
        icon_label.setFont(QFont('Segoe UI Emoji', 32))
        icon_label.setFixedSize(48, 48)
        icon_label.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(icon_label)
        
        # 标题
        title_label = QLabel(self._title)
        title_label.setFont(QFont('Segoe UI', 20, QFont.Bold))
        title_label.setWordWrap(True)
        header_layout.addWidget(title_label, 1)
        
        content_layout.addLayout(header_layout)
        
        # 错误消息
        message_label = QLabel(self._message)
        message_label.setFont(QFont('Segoe UI', 14))
        message_label.setWordWrap(True)
        message_label.setTextFormat(Qt.PlainText)
        content_layout.addWidget(message_label)
        
        # 详情区域（可展开）
        if self._details:
            # 详情展开按钮
            self._details_button = QPushButton("查看详情 ▼")
            self._details_button.setFont(QFont('Segoe UI', 12))
            self._details_button.setCursor(Qt.PointingHandCursor)
            self._details_button.setObjectName("detailsButton")
            self._details_button.clicked.connect(self._toggle_details)
            content_layout.addWidget(self._details_button)
            
            # 详情文本框（初始隐藏）
            self._details_text = QTextEdit()
            self._details_text.setFont(QFont('Consolas', 10))
            self._details_text.setPlainText(self._details)
            self._details_text.setReadOnly(True)
            self._details_text.setMaximumHeight(0)
            self._details_text.setObjectName("detailsText")
            content_layout.addWidget(self._details_text)
        
        # 按钮行
        button_layout = QHBoxLayout()
        button_layout.setSpacing(12)
        button_layout.addStretch()
        
        # 关闭按钮
        close_button = QPushButton("关闭")
        close_button.setFont(QFont('Segoe UI', 14, QFont.Medium))
        close_button.setMinimumSize(100, 44)
        close_button.setCursor(Qt.PointingHandCursor)
        close_button.setObjectName("secondaryButton")
        close_button.clicked.connect(self.reject)
        button_layout.addWidget(close_button)
        
        # 重试按钮（如果提供了回调）
        if self._retry_callback:
            retry_button = QPushButton("重试")
            retry_button.setFont(QFont('Segoe UI', 14, QFont.Medium))
            retry_button.setMinimumSize(100, 44)
            retry_button.setCursor(Qt.PointingHandCursor)
            retry_button.setObjectName("primaryButton")
            retry_button.clicked.connect(self._on_retry)
            button_layout.addWidget(retry_button)
        
        content_layout.addLayout(button_layout)
        
        # 添加内容容器到主布局
        main_layout.addWidget(content_widget)
        
        # 添加阴影效果
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(32)
        shadow.setOffset(0, 8)
        shadow.setColor(Qt.black)
        content_widget.setGraphicsEffect(shadow)
    
    def _apply_styles(self):
        """应用Apple风格样式
        
        需求: 23.1
        """
        bg_color = self._theme.CARD_BG
        text_primary = self._theme.TEXT_PRIMARY
        text_secondary = self._theme.TEXT_SECONDARY
        accent_color = self._theme.ACCENT
        error_color = self._theme.ERROR
        
        style = f"""
            QWidget#contentWidget {{
                background-color: {bg_color};
                border-radius: 12px;
            }}
            
            QLabel {{
                color: {text_primary};
                background-color: transparent;
                border: none;
            }}
            
            QPushButton#primaryButton {{
                background-color: {accent_color};
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                font-weight: 500;
            }}
            
            QPushButton#primaryButton:hover {{
                background-color: {self._theme.ACCENT_HOVER};
            }}
            
            QPushButton#primaryButton:pressed {{
                background-color: {accent_color};
            }}
            
            QPushButton#secondaryButton {{
                background-color: transparent;
                color: {text_primary};
                border: 2px solid {text_secondary};
                border-radius: 8px;
                padding: 10px 20px;
                font-weight: 500;
            }}
            
            QPushButton#secondaryButton:hover {{
                background-color: rgba(255, 255, 255, 0.05);
            }}
            
            QPushButton#secondaryButton:pressed {{
                background-color: rgba(255, 255, 255, 0.02);
            }}
            
            QPushButton#detailsButton {{
                background-color: transparent;
                color: {accent_color};
                border: none;
                text-align: left;
                padding: 8px 0px;
            }}
            
            QPushButton#detailsButton:hover {{
                color: {self._theme.ACCENT_HOVER};
            }}
            
            QTextEdit#detailsText {{
                background-color: rgba(0, 0, 0, 0.2);
                color: {text_secondary};
                border: 1px solid {text_secondary};
                border-radius: 8px;
                padding: 12px;
            }}
        """
        
        self.setStyleSheet(style)
    
    def _toggle_details(self):
        """切换详情展开/收起
        
        需求: 23.9
        """
        if not hasattr(self, '_details_text'):
            return
        
        self._details_expanded = not self._details_expanded
        
        # 更新按钮文字
        if self._details_expanded:
            self._details_button.setText("隐藏详情 ▲")
            target_height = 200
        else:
            self._details_button.setText("查看详情 ▼")
            target_height = 0
        
        # 创建展开/收起动画
        animation = QPropertyAnimation(self._details_text, b"maximumHeight")
        animation.setDuration(AppleAnimation.NORMAL)
        animation.setStartValue(self._details_text.maximumHeight())
        animation.setEndValue(target_height)
        animation.setEasingCurve(QEasingCurve.InOutCubic)
        animation.start()
        
        # 调整对话框大小
        self.adjustSize()
        
        self.logger.debug(f"详情{'展开' if self._details_expanded else '收起'}")
    
    def _on_retry(self):
        """重试按钮点击处理
        
        需求: 23.4
        """
        if self._retry_callback:
            try:
                self.logger.info("执行重试操作")
                self._retry_callback()
                self.accept()
            except Exception as e:
                self.logger.error(f"重试操作失败: {str(e)}", exc_info=True)
                # 可以在这里显示新的错误对话框
    
    @staticmethod
    def show_connection_error(
        message: str = "无法连接到服务器，请检查网络连接",
        details: Optional[str] = None,
        retry_callback: Optional[Callable] = None,
        parent: Optional[QWidget] = None
    ) -> 'AppleErrorDialog':
        """显示连接错误对话框
        
        Args:
            message: 错误消息
            details: 技术详情
            retry_callback: 重试回调函数
            parent: 父组件
        
        Returns:
            AppleErrorDialog对象
        
        需求: 23.2, 23.3
        """
        dialog = AppleErrorDialog(
            title="连接失败",
            message=message,
            error_type='connection',
            details=details,
            retry_callback=retry_callback,
            parent=parent
        )
        dialog.exec_()
        return dialog
    
    @staticmethod
    def show_file_error(
        message: str = "无法访问文件，请检查文件路径和权限",
        details: Optional[str] = None,
        retry_callback: Optional[Callable] = None,
        parent: Optional[QWidget] = None
    ) -> 'AppleErrorDialog':
        """显示文件错误对话框
        
        Args:
            message: 错误消息
            details: 技术详情
            retry_callback: 重试回调函数
            parent: 父组件
        
        Returns:
            AppleErrorDialog对象
        
        需求: 23.2, 23.3
        """
        dialog = AppleErrorDialog(
            title="文件访问失败",
            message=message,
            error_type='file',
            details=details,
            retry_callback=retry_callback,
            parent=parent
        )
        dialog.exec_()
        return dialog
    
    @staticmethod
    def show_permission_error(
        message: str = "没有足够的权限执行此操作",
        details: Optional[str] = None,
        parent: Optional[QWidget] = None
    ) -> 'AppleErrorDialog':
        """显示权限错误对话框
        
        Args:
            message: 错误消息
            details: 技术详情
            parent: 父组件
        
        Returns:
            AppleErrorDialog对象
        
        需求: 23.2, 23.3
        """
        dialog = AppleErrorDialog(
            title="权限不足",
            message=message,
            error_type='permission',
            details=details,
            parent=parent
        )
        dialog.exec_()
        return dialog
    
    @staticmethod
    def show_data_error(
        message: str = "数据格式错误或已损坏",
        details: Optional[str] = None,
        retry_callback: Optional[Callable] = None,
        parent: Optional[QWidget] = None
    ) -> 'AppleErrorDialog':
        """显示数据错误对话框
        
        Args:
            message: 错误消息
            details: 技术详情
            retry_callback: 重试回调函数
            parent: 父组件
        
        Returns:
            AppleErrorDialog对象
        
        需求: 23.2, 23.3
        """
        dialog = AppleErrorDialog(
            title="数据错误",
            message=message,
            error_type='data',
            details=details,
            retry_callback=retry_callback,
            parent=parent
        )
        dialog.exec_()
        return dialog
    
    @staticmethod
    def show_general_error(
        title: str = "操作失败",
        message: str = "发生了一个错误，请稍后重试",
        details: Optional[str] = None,
        retry_callback: Optional[Callable] = None,
        parent: Optional[QWidget] = None
    ) -> 'AppleErrorDialog':
        """显示通用错误对话框
        
        Args:
            title: 错误标题
            message: 错误消息
            details: 技术详情
            retry_callback: 重试回调函数
            parent: 父组件
        
        Returns:
            AppleErrorDialog对象
        
        需求: 23.2, 23.3
        """
        dialog = AppleErrorDialog(
            title=title,
            message=message,
            error_type='general',
            details=details,
            retry_callback=retry_callback,
            parent=parent
        )
        dialog.exec_()
        return dialog


# 便捷函数

def show_error(
    title: str,
    message: str,
    details: Optional[str] = None,
    retry_callback: Optional[Callable] = None,
    parent: Optional[QWidget] = None
) -> AppleErrorDialog:
    """显示错误对话框（通用）
    
    Args:
        title: 错误标题
        message: 错误消息
        details: 技术详情
        retry_callback: 重试回调函数
        parent: 父组件
    
    Returns:
        AppleErrorDialog对象
    """
    return AppleErrorDialog.show_general_error(
        title=title,
        message=message,
        details=details,
        retry_callback=retry_callback,
        parent=parent
    )
