# -*- coding: utf-8 -*-
"""
动画工具模块

提供可复用的动画效果，包括展开/折叠、淡入淡出等。
需求 15.2: 为可折叠组件添加高度动画，持续时间150-250ms
"""

from PyQt5.QtCore import QPropertyAnimation, QEasingCurve, QObject, pyqtSignal
from PyQt5.QtWidgets import QWidget


class CollapsibleAnimation(QObject):
    """可折叠组件动画类
    
    为组件提供平滑的展开/折叠动画效果。
    
    Signals:
        animation_finished: 动画完成信号
    """
    
    animation_finished = pyqtSignal(bool)  # True=展开完成, False=折叠完成
    
    def __init__(self, widget: QWidget, duration: int = 200):
        """初始化可折叠动画
        
        Args:
            widget: 要应用动画的组件
            duration: 动画持续时间(ms)，默认200ms
        """
        super().__init__()
        self.widget = widget
        self.duration = duration
        self._animation = None
        self._is_expanded = True
        self._collapsed_height = 0
        self._expanded_height = widget.sizeHint().height()
    
    def set_expanded_height(self, height: int):
        """设置展开时的高度
        
        Args:
            height: 展开高度(px)
        """
        self._expanded_height = height
    
    def set_collapsed_height(self, height: int):
        """设置折叠时的高度
        
        Args:
            height: 折叠高度(px)，默认0表示完全隐藏
        """
        self._collapsed_height = height
    
    def toggle(self):
        """切换展开/折叠状态"""
        if self._is_expanded:
            self.collapse()
        else:
            self.expand()
    
    def expand(self):
        """展开组件"""
        if self._is_expanded:
            return
        
        self._animate_height(self._collapsed_height, self._expanded_height)
        self._is_expanded = True
    
    def collapse(self):
        """折叠组件"""
        if not self._is_expanded:
            return
        
        self._animate_height(self._expanded_height, self._collapsed_height)
        self._is_expanded = False
    
    def _animate_height(self, start_height: int, end_height: int):
        """执行高度动画
        
        Args:
            start_height: 起始高度
            end_height: 结束高度
        """
        # 停止正在进行的动画
        if self._animation and self._animation.state() == QPropertyAnimation.Running:
            self._animation.stop()
        
        # 创建新动画
        self._animation = QPropertyAnimation(self.widget, b"maximumHeight")
        self._animation.setDuration(self.duration)
        self._animation.setStartValue(start_height)
        self._animation.setEndValue(end_height)
        self._animation.setEasingCurve(QEasingCurve.InOutQuad)
        
        # 连接完成信号
        self._animation.finished.connect(lambda: self.animation_finished.emit(self._is_expanded))
        
        # 开始动画
        self._animation.start()
    
    def is_expanded(self) -> bool:
        """获取当前展开状态
        
        Returns:
            True表示已展开，False表示已折叠
        """
        return self._is_expanded


class SmoothHeightAnimation:
    """平滑高度动画工具类
    
    提供简单的高度动画功能，不需要维护状态。
    """
    
    @staticmethod
    def animate_to_height(widget: QWidget, target_height: int, duration: int = 200,
                         callback=None) -> QPropertyAnimation:
        """将组件动画到指定高度
        
        Args:
            widget: 目标组件
            target_height: 目标高度(px)
            duration: 动画持续时间(ms)
            callback: 动画完成回调函数
        
        Returns:
            QPropertyAnimation对象
        """
        animation = QPropertyAnimation(widget, b"maximumHeight")
        animation.setDuration(duration)
        animation.setStartValue(widget.height())
        animation.setEndValue(target_height)
        animation.setEasingCurve(QEasingCurve.InOutQuad)
        
        if callback:
            animation.finished.connect(callback)
        
        animation.start()
        return animation
    
    @staticmethod
    def animate_height_change(widget: QWidget, start_height: int, end_height: int,
                             duration: int = 200, callback=None) -> QPropertyAnimation:
        """执行高度变化动画
        
        Args:
            widget: 目标组件
            start_height: 起始高度(px)
            end_height: 结束高度(px)
            duration: 动画持续时间(ms)
            callback: 动画完成回调函数
        
        Returns:
            QPropertyAnimation对象
        """
        animation = QPropertyAnimation(widget, b"maximumHeight")
        animation.setDuration(duration)
        animation.setStartValue(start_height)
        animation.setEndValue(end_height)
        animation.setEasingCurve(QEasingCurve.InOutQuad)
        
        if callback:
            animation.finished.connect(callback)
        
        animation.start()
        return animation
