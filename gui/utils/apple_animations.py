# -*- coding: utf-8 -*-
"""
Apple风格动画系统

提供Apple风格的动画效果，包括时长定义、缓动函数、通用动画工具类、
悬停放大效果、淡入淡出效果等。

需求: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6
验证属性: 属性3（动画流畅度保证）, 属性8（卡片悬停效果）, 属性9（数值变化动画）
"""

from PyQt5.QtCore import (
    QPropertyAnimation, QEasingCurve, QObject, pyqtSignal,
    QParallelAnimationGroup, QSequentialAnimationGroup, Qt, QVariantAnimation
)
from PyQt5.QtWidgets import QWidget, QGraphicsOpacityEffect
from typing import Optional, Callable


class AppleAnimation:
    """Apple风格动画时长定义
    
    定义Apple标准的动画时长：
    - FAST: 150ms（快速动画，按钮点击、悬停）
    - NORMAL: 300ms（正常动画，页面切换、对话框）
    - SLOW: 500ms（慢速动画，数值变化、大型元素）
    
    需求: 3.1, 3.2, 3.3, 3.4
    """
    
    # 动画时长（毫秒）
    FAST = 150      # 快速动画（按钮点击、悬停）
    NORMAL = 300    # 正常动画（页面切换、对话框）
    SLOW = 500      # 慢速动画（数值变化、大型元素）
    
    # 缓动函数
    EASE_OUT = QEasingCurve.OutCubic      # 默认（大多数动画）
    EASE_IN_OUT = QEasingCurve.InOutCubic # 双向（页面切换）
    EASE_SPRING = QEasingCurve.OutBack    # 弹性（特殊效果）
    
    # 动画参数
    HOVER_SCALE = 1.02      # 悬停放大比例
    CLICK_SCALE = 0.95      # 点击缩小比例
    FADE_OPACITY = 0.0      # 淡出透明度


class AppleAnimationUtils:
    """Apple风格动画工具类
    
    提供通用的动画创建和管理功能。
    
    需求: 3.5, 3.6
    验证属性: 属性3（动画流畅度保证）
    """
    
    @staticmethod
    def create_optimized_animation(
        widget: QWidget,
        property_name: bytes,
        duration: int = AppleAnimation.NORMAL,
        easing: QEasingCurve.Type = AppleAnimation.EASE_OUT
    ) -> QPropertyAnimation:
        """创建优化的属性动画
        
        Args:
            widget: 目标组件
            property_name: 属性名称（如 b"pos", b"size", b"opacity"）
            duration: 动画时长（毫秒）
            easing: 缓动函数类型
        
        Returns:
            QPropertyAnimation对象
        
        需求: 3.5
        """
        animation = QPropertyAnimation(widget, property_name)
        animation.setDuration(duration)
        animation.setEasingCurve(easing)
        
        # 启用GPU加速优化
        widget.setAttribute(Qt.WA_OpaquePaintEvent)
        
        return animation
    
    @staticmethod
    def create_fade_animation(
        widget: QWidget,
        start_opacity: float = 1.0,
        end_opacity: float = 0.0,
        duration: int = AppleAnimation.NORMAL,
        callback: Optional[Callable] = None
    ) -> QPropertyAnimation:
        """创建淡入淡出动画
        
        Args:
            widget: 目标组件
            start_opacity: 起始透明度（0.0-1.0）
            end_opacity: 结束透明度（0.0-1.0）
            duration: 动画时长（毫秒）
            callback: 动画完成回调函数
        
        Returns:
            QPropertyAnimation对象
        
        需求: 3.1
        """
        # 确保组件有透明度效果
        if not widget.graphicsEffect():
            opacity_effect = QGraphicsOpacityEffect(widget)
            widget.setGraphicsEffect(opacity_effect)
        
        opacity_effect = widget.graphicsEffect()
        opacity_effect.setOpacity(start_opacity)
        
        animation = QPropertyAnimation(opacity_effect, b"opacity")
        animation.setDuration(duration)
        animation.setStartValue(start_opacity)
        animation.setEndValue(end_opacity)
        animation.setEasingCurve(AppleAnimation.EASE_IN_OUT)
        
        if callback:
            animation.finished.connect(callback)
        
        return animation
    
    @staticmethod
    def create_hover_scale_animation(
        widget: QWidget,
        scale: float = AppleAnimation.HOVER_SCALE,
        duration: int = AppleAnimation.FAST
    ) -> QPropertyAnimation:
        """创建悬停放大动画
        
        Args:
            widget: 目标组件
            scale: 放大比例（默认1.02）
            duration: 动画时长（毫秒，默认150ms）
        
        Returns:
            QPropertyAnimation对象
        
        需求: 3.2
        验证属性: 属性8（卡片悬停效果）
        """
        # 注意：PyQt5不直接支持scale属性，需要使用QGraphicsScale或自定义属性
        # 这里我们使用geometry来模拟缩放效果
        animation = QPropertyAnimation(widget, b"geometry")
        animation.setDuration(duration)
        animation.setEasingCurve(AppleAnimation.EASE_OUT)
        
        return animation
    
    @staticmethod
    def create_value_change_animation(
        widget: QObject,
        property_name: bytes,
        start_value: float,
        end_value: float,
        duration: int = AppleAnimation.SLOW,
        callback: Optional[Callable] = None
    ) -> QPropertyAnimation:
        """创建数值变化动画
        
        用于平滑过渡数值显示，避免突变。
        
        Args:
            widget: 目标对象
            property_name: 属性名称
            start_value: 起始值
            end_value: 结束值
            duration: 动画时长（毫秒，默认500ms）
            callback: 动画完成回调函数
        
        Returns:
            QPropertyAnimation对象
        
        需求: 3.4
        验证属性: 属性9（数值变化动画）
        """
        animation = QPropertyAnimation(widget, property_name)
        animation.setDuration(duration)
        animation.setStartValue(start_value)
        animation.setEndValue(end_value)
        animation.setEasingCurve(AppleAnimation.EASE_OUT)
        
        if callback:
            animation.finished.connect(callback)
        
        return animation


class HoverScaleEffect(QObject):
    """悬停放大效果类
    
    为组件提供Apple风格的悬停放大效果（scale 1.02）。
    
    需求: 3.2
    验证属性: 属性8（卡片悬停效果）
    """
    
    def __init__(
        self,
        widget: QWidget,
        scale: float = AppleAnimation.HOVER_SCALE,
        duration: int = AppleAnimation.FAST
    ):
        """初始化悬停放大效果
        
        Args:
            widget: 目标组件
            scale: 放大比例（默认1.02）
            duration: 动画时长（毫秒，默认150ms）
        """
        super().__init__(widget)
        self.widget = widget
        self.scale = scale
        self.duration = duration
        self._original_geometry = None
        self._scale_animation = None
        
        # 安装事件过滤器
        widget.installEventFilter(self)
    
    def eventFilter(self, obj, event):
        """事件过滤器，处理鼠标进入和离开事件"""
        if obj == self.widget:
            if event.type() == event.Enter:
                self._on_hover_enter()
            elif event.type() == event.Leave:
                self._on_hover_leave()
        
        return super().eventFilter(obj, event)
    
    def _on_hover_enter(self):
        """鼠标进入事件处理"""
        if self._scale_animation and self._scale_animation.state() == QPropertyAnimation.Running:
            self._scale_animation.stop()
        
        # 保存原始几何信息
        if not self._original_geometry:
            self._original_geometry = self.widget.geometry()
        
        # 计算放大后的几何信息
        original = self._original_geometry
        center_x = original.x() + original.width() / 2
        center_y = original.y() + original.height() / 2
        
        new_width = int(original.width() * self.scale)
        new_height = int(original.height() * self.scale)
        new_x = int(center_x - new_width / 2)
        new_y = int(center_y - new_height / 2)
        
        # 创建放大动画
        self._scale_animation = QPropertyAnimation(self.widget, b"geometry")
        self._scale_animation.setDuration(self.duration)
        self._scale_animation.setStartValue(self.widget.geometry())
        self._scale_animation.setEndValue(
            self.widget.geometry().__class__(new_x, new_y, new_width, new_height)
        )
        self._scale_animation.setEasingCurve(AppleAnimation.EASE_OUT)
        self._scale_animation.start()
    
    def _on_hover_leave(self):
        """鼠标离开事件处理"""
        if self._scale_animation and self._scale_animation.state() == QPropertyAnimation.Running:
            self._scale_animation.stop()
        
        if not self._original_geometry:
            return
        
        # 创建恢复动画
        self._scale_animation = QPropertyAnimation(self.widget, b"geometry")
        self._scale_animation.setDuration(self.duration)
        self._scale_animation.setStartValue(self.widget.geometry())
        self._scale_animation.setEndValue(self._original_geometry)
        self._scale_animation.setEasingCurve(AppleAnimation.EASE_OUT)
        self._scale_animation.start()


class FadeEffect:
    """淡入淡出效果类
    
    提供便捷的淡入淡出动画方法。
    
    需求: 3.1
    """
    
    @staticmethod
    def fade_in(
        widget: QWidget,
        duration: int = AppleAnimation.NORMAL,
        callback: Optional[Callable] = None
    ) -> QPropertyAnimation:
        """淡入效果
        
        Args:
            widget: 目标组件
            duration: 动画时长（毫秒）
            callback: 动画完成回调函数
        
        Returns:
            QPropertyAnimation对象
        """
        widget.show()
        return AppleAnimationUtils.create_fade_animation(
            widget, 0.0, 1.0, duration, callback
        )
    
    @staticmethod
    def fade_out(
        widget: QWidget,
        duration: int = AppleAnimation.NORMAL,
        callback: Optional[Callable] = None,
        hide_on_finish: bool = True
    ) -> QPropertyAnimation:
        """淡出效果
        
        Args:
            widget: 目标组件
            duration: 动画时长（毫秒）
            callback: 动画完成回调函数
            hide_on_finish: 动画完成后是否隐藏组件
        
        Returns:
            QPropertyAnimation对象
        """
        def on_finished():
            if hide_on_finish:
                widget.hide()
            if callback:
                callback()
        
        return AppleAnimationUtils.create_fade_animation(
            widget, 1.0, 0.0, duration, on_finished
        )
    
    @staticmethod
    def fade_transition(
        widget: QWidget,
        transition_callback: Callable,
        duration: int = AppleAnimation.NORMAL
    ) -> QSequentialAnimationGroup:
        """淡入淡出过渡效果
        
        先淡出，执行过渡回调，再淡入。
        
        Args:
            widget: 目标组件
            transition_callback: 过渡时执行的回调函数
            duration: 单次动画时长（毫秒）
        
        Returns:
            QSequentialAnimationGroup对象
        """
        # 创建淡出动画
        fade_out_anim = AppleAnimationUtils.create_fade_animation(
            widget, 1.0, 0.0, duration // 2
        )
        
        # 创建淡入动画
        fade_in_anim = AppleAnimationUtils.create_fade_animation(
            widget, 0.0, 1.0, duration // 2
        )
        
        # 在淡出完成后执行过渡回调
        fade_out_anim.finished.connect(transition_callback)
        
        # 创建顺序动画组
        animation_group = QSequentialAnimationGroup()
        animation_group.addAnimation(fade_out_anim)
        animation_group.addAnimation(fade_in_anim)
        
        return animation_group


class NumberCounterAnimation(QObject):
    """数字滚动动画类
    
    为数值显示提供平滑的滚动效果。
    
    需求: 3.4
    验证属性: 属性9（数值变化动画）
    """
    
    value_changed = pyqtSignal(float)
    
    def __init__(
        self,
        start_value: float = 0.0,
        end_value: float = 0.0,
        duration: int = AppleAnimation.SLOW,
        parent: Optional[QObject] = None
    ):
        """初始化数字滚动动画
        
        Args:
            start_value: 起始值
            end_value: 结束值
            duration: 动画时长（毫秒，默认500ms）
            parent: 父对象
        """
        super().__init__(parent)
        self._animation = QVariantAnimation()
        self._animation.setDuration(duration)
        self._animation.setStartValue(start_value)
        self._animation.setEndValue(end_value)
        self._animation.setEasingCurve(AppleAnimation.EASE_OUT)
        self._animation.valueChanged.connect(self.value_changed.emit)
    
    def animate_to(self, end_value: float, duration: Optional[int] = None):
        """动画到指定值
        
        Args:
            end_value: 目标值
            duration: 动画时长（毫秒），如果为None则使用初始化时的时长
        """
        if self._animation.state() == QVariantAnimation.Running:
            self._animation.stop()
        
        current_value = self._animation.currentValue()
        if current_value is None:
            current_value = self._animation.startValue()
        
        self._animation.setStartValue(current_value)
        self._animation.setEndValue(end_value)
        
        if duration is not None:
            self._animation.setDuration(duration)
        
        self._animation.start()
    
    def stop(self):
        """停止动画"""
        if self._animation.state() == QVariantAnimation.Running:
            self._animation.stop()
    
    def current_value(self) -> float:
        """获取当前值"""
        value = self._animation.currentValue()
        return value if value is not None else self._animation.startValue()


# 便捷函数

def apply_hover_scale(widget: QWidget, scale: float = AppleAnimation.HOVER_SCALE) -> HoverScaleEffect:
    """为组件应用悬停放大效果
    
    Args:
        widget: 目标组件
        scale: 放大比例（默认1.02）
    
    Returns:
        HoverScaleEffect对象
    
    需求: 3.2
    验证属性: 属性8（卡片悬停效果）
    """
    return HoverScaleEffect(widget, scale)


def fade_in_widget(widget: QWidget, duration: int = AppleAnimation.NORMAL) -> QPropertyAnimation:
    """淡入组件
    
    Args:
        widget: 目标组件
        duration: 动画时长（毫秒）
    
    Returns:
        QPropertyAnimation对象
    
    需求: 3.1
    """
    animation = FadeEffect.fade_in(widget, duration)
    animation.start()
    return animation


def fade_out_widget(
    widget: QWidget,
    duration: int = AppleAnimation.NORMAL,
    hide_on_finish: bool = True
) -> QPropertyAnimation:
    """淡出组件
    
    Args:
        widget: 目标组件
        duration: 动画时长（毫秒）
        hide_on_finish: 动画完成后是否隐藏组件
    
    Returns:
        QPropertyAnimation对象
    
    需求: 3.1
    """
    animation = FadeEffect.fade_out(widget, duration, hide_on_finish=hide_on_finish)
    animation.start()
    return animation
