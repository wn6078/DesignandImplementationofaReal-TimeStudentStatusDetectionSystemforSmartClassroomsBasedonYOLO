# -*- coding: utf-8 -*-
"""
Chrome风格Toast通知组件

从窗口顶部中央滑入, 3秒后自动消失。
支持4种类型: success / warning / error / info
"""

from PyQt5.QtWidgets import QWidget, QLabel, QHBoxLayout, QPushButton, QGraphicsOpacityEffect
from PyQt5.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QPoint
from PyQt5.QtGui import QFont


class ChromeToast(QWidget):
    """Chrome风格Toast通知
    
    Args:
        message: 通知文本
        toast_type: 通知类型 (success/warning/error/info)
        duration: 自动消失时间(毫秒), 默认3000
        parent: 父组件
    """
    
    # 颜色配置
    TYPE_CONFIG = {
        "success": {"border": "#34a853", "icon": "✓", "icon_bg": "#34a853"},
        "warning": {"border": "#fbbc04", "icon": "⚠", "icon_bg": "#fbbc04"},
        "error":   {"border": "#ea4335", "icon": "✕", "icon_bg": "#ea4335"},
        "info":    {"border": "#1a73e8", "icon": "ℹ", "icon_bg": "#1a73e8"},
    }
    
    def __init__(self, message: str, toast_type: str = "info", duration: int = 3000, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        
        self._duration = duration
        cfg = self.TYPE_CONFIG.get(toast_type, self.TYPE_CONFIG["info"])
        
        # 容器
        container = QWidget(self)
        container.setStyleSheet(f"""
            QWidget {{
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-left: 4px solid {cfg['border']};
                border-radius: 8px;
            }}
        """)
        
        layout = QHBoxLayout(container)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)
        
        # 图标
        icon_label = QLabel(cfg["icon"])
        icon_label.setFixedSize(24, 24)
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setStyleSheet(f"""
            QLabel {{
                background-color: {cfg['icon_bg']};
                color: #ffffff;
                border-radius: 12px;
                font-size: 12px;
                font-weight: bold;
                border: none;
            }}
        """)
        layout.addWidget(icon_label)
        
        # 消息文本
        msg_label = QLabel(message)
        msg_label.setStyleSheet("""
            QLabel {
                color: #202124;
                font-size: 13px;
                border: none;
                background: transparent;
            }
        """)
        msg_label.setWordWrap(True)
        layout.addWidget(msg_label, 1)
        
        # 关闭按钮
        close_btn = QPushButton("×")
        close_btn.setFixedSize(20, 20)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("""
            QPushButton {
                border: none;
                background: transparent;
                color: #5f6368;
                font-size: 16px;
                font-weight: bold;
                border-radius: 10px;
            }
            QPushButton:hover {
                background-color: #f1f3f4;
                color: #202124;
            }
        """)
        close_btn.clicked.connect(self._fade_out)
        layout.addWidget(close_btn)
        
        # 设置容器大小
        container.setFixedWidth(380)
        container.adjustSize()
        
        # 主布局
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(container)
        self.adjustSize()
        
        # 透明度效果
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)
        
        # 自动关闭定时器
        self._auto_close_timer = QTimer(self)
        self._auto_close_timer.setSingleShot(True)
        self._auto_close_timer.timeout.connect(self._fade_out)
    
    def show_toast(self):
        """在父窗口顶部中央显示Toast"""
        parent = self.parent()
        if parent:
            # 计算位置：父窗口顶部中央
            parent_rect = parent.rect()
            x = parent.mapToGlobal(parent_rect.topLeft()).x() + (parent_rect.width() - self.width()) // 2
            y = parent.mapToGlobal(parent_rect.topLeft()).y() + 60
            self.move(x, y)
        
        self.show()
        self.raise_()
        
        # 淡入动画
        self._fade_in_anim = QPropertyAnimation(self._opacity, b"opacity")
        self._fade_in_anim.setDuration(200)
        self._fade_in_anim.setStartValue(0.0)
        self._fade_in_anim.setEndValue(1.0)
        self._fade_in_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._fade_in_anim.start()
        
        # 启动自动关闭
        self._auto_close_timer.start(self._duration)
    
    def _fade_out(self):
        """淡出并关闭"""
        self._auto_close_timer.stop()
        
        self._fade_out_anim = QPropertyAnimation(self._opacity, b"opacity")
        self._fade_out_anim.setDuration(200)
        self._fade_out_anim.setStartValue(1.0)
        self._fade_out_anim.setEndValue(0.0)
        self._fade_out_anim.setEasingCurve(QEasingCurve.InCubic)
        self._fade_out_anim.finished.connect(self.close)
        self._fade_out_anim.start()
