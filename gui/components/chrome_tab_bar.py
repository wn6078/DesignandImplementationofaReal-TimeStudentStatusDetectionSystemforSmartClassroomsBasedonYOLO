# -*- coding: utf-8 -*-
"""
Chrome风格顶部标签栏

实现 Chrome 浏览器式的水平标签导航，4 个等宽标签页，
激活状态显示蓝色底部指示线。
"""

from PyQt5.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton, QSizePolicy
from PyQt5.QtCore import pyqtSignal, Qt, QPropertyAnimation, QRect, QEasingCurve
from PyQt5.QtGui import QPainter, QColor, QFont


class ChromeTabBar(QWidget):
    """Chrome风格标签栏
    
    Signals:
        tab_clicked(str): 标签被点击时发出，参数为页面名称
    """
    
    tab_clicked = pyqtSignal(str)
    
    # Design tokens
    BG_COLOR = "#ffffff"
    BORDER_COLOR = "#e0e0e0"
    TEXT_COLOR = "#5f6368"
    TEXT_ACTIVE_COLOR = "#1a73e8"
    INDICATOR_COLOR = "#1a73e8"
    HOVER_BG = "#f1f3f4"
    TAB_HEIGHT = 48
    INDICATOR_HEIGHT = 3
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._tabs = []  # [(name, icon, label)]
        self._active_tab = None
        self._tab_buttons = []
        
        self.setFixedHeight(self.TAB_HEIGHT)
        self.setStyleSheet(f"""
            ChromeTabBar {{
                background-color: {self.BG_COLOR};
                border-bottom: 1px solid {self.BORDER_COLOR};
            }}
        """)
        
        # 主布局
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(16, 0, 16, 0)
        self._layout.setSpacing(0)
        
        # 左侧标签区域
        self._tabs_container = QWidget()
        self._tabs_layout = QHBoxLayout(self._tabs_container)
        self._tabs_layout.setContentsMargins(0, 0, 0, 0)
        self._tabs_layout.setSpacing(0)
        self._layout.addWidget(self._tabs_container, 1)
        
        # 右侧标题
        self._title_label = QLabel("智慧课堂行为分析系统")
        self._title_label.setStyleSheet(f"""
            QLabel {{
                color: #202124;
                font-size: 14px;
                font-weight: bold;
                padding-right: 8px;
            }}
        """)
        self._title_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self._layout.addWidget(self._title_label, 0)
    
    def add_tab(self, name: str, icon: str, label: str):
        """添加一个标签页
        
        Args:
            name: 页面唯一标识名
            icon: 图标(emoji)
            label: 显示文本
        """
        tab_info = (name, icon, label)
        self._tabs.append(tab_info)
        
        btn = QPushButton(f"  {icon}  {label}")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(self.TAB_HEIGHT)
        btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        btn.setStyleSheet(self._get_tab_style(False))
        btn.clicked.connect(lambda checked, n=name: self._on_tab_clicked(n))
        
        self._tab_buttons.append((name, btn))
        self._tabs_layout.addWidget(btn)
        
        # 第一个标签自动激活
        if len(self._tabs) == 1:
            self.set_active_tab(name)
    
    def set_active_tab(self, name: str):
        """设置激活的标签页"""
        self._active_tab = name
        for tab_name, btn in self._tab_buttons:
            is_active = (tab_name == name)
            btn.setStyleSheet(self._get_tab_style(is_active))
        self.update()
    
    def _on_tab_clicked(self, name: str):
        """标签点击处理"""
        if name != self._active_tab:
            self.set_active_tab(name)
            self.tab_clicked.emit(name)
    
    def _get_tab_style(self, active: bool) -> str:
        """获取标签按钮样式"""
        if active:
            return f"""
                QPushButton {{
                    background-color: transparent;
                    border: none;
                    border-bottom: {self.INDICATOR_HEIGHT}px solid {self.INDICATOR_COLOR};
                    color: {self.TEXT_ACTIVE_COLOR};
                    font-size: 14px;
                    font-weight: bold;
                    padding: 0 16px;
                    text-align: center;
                }}
                QPushButton:hover {{
                    background-color: {self.HOVER_BG};
                }}
            """
        else:
            return f"""
                QPushButton {{
                    background-color: transparent;
                    border: none;
                    border-bottom: {self.INDICATOR_HEIGHT}px solid transparent;
                    color: {self.TEXT_COLOR};
                    font-size: 14px;
                    font-weight: normal;
                    padding: 0 16px;
                    text-align: center;
                }}
                QPushButton:hover {{
                    background-color: {self.HOVER_BG};
                    color: #202124;
                }}
            """
