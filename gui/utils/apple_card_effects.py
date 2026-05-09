# -*- coding: utf-8 -*-
"""
Apple风格卡片交互效果

提供统一的卡片悬停效果、阴影效果和交互动画，确保所有卡片组件具有一致的Apple风格交互体验。

需求: requirements.md 需求3.2
验证属性: 属性8（卡片悬停效果）
"""

import logging
from typing import Optional
from PyQt5.QtWidgets import QWidget, QGraphicsDropShadowEffect
from PyQt5.QtCore import QPropertyAnimation, QEasingCurve, QRect, QObject, Qt, QEvent
from PyQt5.QtGui import QColor

from gui.utils.apple_animations import AppleAnimation
from gui.themes.apple_theme_manager import AppleThemeManager


class AppleCardHoverEffect(QObject):
    """Apple风格卡片悬停效果
    
    为卡片组件提供统一的悬停交互效果：
    - 悬停放大（scale 1.02）
    - 阴影加深（从LIGHT到MEDIUM）
    - 动画时长150ms
    
    使用方法:
        card = MyCardWidget()
        hover_effect = AppleCardHoverEffect(card)
    
    需求: 3.2
    验证属性: 属性8（卡片悬停效果）
    """
    
    def __init__(
        self,
        widget: QWidget,
        scale: float = AppleAnimation.HOVER_SCALE,
        duration: int = AppleAnimation.FAST,
        enable_shadow: bool = True
    ):
        """初始化卡片悬停效果
        
        Args:
            widget: 目标卡片组件
            scale: 悬停放大比例（默认1.02）
            duration: 动画时长（毫秒，默认150ms）
            enable_shadow: 是否启用阴影效果（默认True）
        """
        super().__init__(widget)
        self.logger = logging.getLogger('AppleCardHoverEffect')
        
        self.widget = widget
        self.scale = scale
        self.duration = duration
        self.enable_shadow = enable_shadow
        
        self._theme = AppleThemeManager.get_current_theme()
        self._original_geometry = None
        self._scale_animation = None
        self._is_hovered = False
        
        # 如果启用阴影，设置初始阴影效果
        if self.enable_shadow:
            self._setup_shadow()
        
        # 安装事件过滤器
        widget.installEventFilter(self)
        
        self.logger.debug(f"为组件 {widget.__class__.__name__} 添加悬停效果")
    
    def _setup_shadow(self):
        """设置初始阴影效果（LIGHT）"""
        # 检查是否已有阴影效果
        existing_effect = self.widget.graphicsEffect()
        if isinstance(existing_effect, QGraphicsDropShadowEffect):
            # 已有阴影，更新参数
            self._shadow = existing_effect
        else:
            # 创建新阴影
            self._shadow = QGraphicsDropShadowEffect(self.widget)
            self.widget.setGraphicsEffect(self._shadow)
        
        # 设置LIGHT阴影参数
        self._shadow.setBlurRadius(8)
        self._shadow.setXOffset(0)
        self._shadow.setYOffset(2)
        self._shadow.setColor(QColor(0, 0, 0, 25))  # rgba(0,0,0,0.1)
    
    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        """事件过滤器，处理鼠标进入和离开事件"""
        if obj == self.widget:
            if event.type() == QEvent.Enter:
                self._on_hover_enter()
            elif event.type() == QEvent.Leave:
                self._on_hover_leave()
        
        return super().eventFilter(obj, event)
    
    def _on_hover_enter(self):
        """鼠标进入事件处理（悬停效果）
        
        需求: 3.2
        验证属性: 属性8（卡片悬停效果）
        """
        if self._is_hovered:
            return
        
        self._is_hovered = True
        
        # 停止正在进行的动画
        if self._scale_animation and self._scale_animation.state() == QPropertyAnimation.Running:
            self._scale_animation.stop()
        
        # 保存原始几何信息
        if not self._original_geometry:
            self._original_geometry = self.widget.geometry()
        
        # 计算放大后的几何信息（scale 1.02）
        original = self._original_geometry
        center_x = original.x() + original.width() / 2
        center_y = original.y() + original.height() / 2
        
        new_width = int(original.width() * self.scale)
        new_height = int(original.height() * self.scale)
        new_x = int(center_x - new_width / 2)
        new_y = int(center_y - new_height / 2)
        
        target_geometry = QRect(new_x, new_y, new_width, new_height)
        
        # 创建放大动画（150ms）
        self._scale_animation = QPropertyAnimation(self.widget, b"geometry")
        self._scale_animation.setDuration(self.duration)
        self._scale_animation.setStartValue(self.widget.geometry())
        self._scale_animation.setEndValue(target_geometry)
        self._scale_animation.setEasingCurve(AppleAnimation.EASE_OUT)
        self._scale_animation.start()
        
        # 加深阴影（从LIGHT到MEDIUM）
        if self.enable_shadow and self._shadow:
            self._shadow.setBlurRadius(16)
            self._shadow.setYOffset(4)
            self._shadow.setColor(QColor(0, 0, 0, 51))  # rgba(0,0,0,0.2)
        
        self.logger.debug(f"卡片悬停进入: {self.widget.__class__.__name__}")
    
    def _on_hover_leave(self):
        """鼠标离开事件处理（恢复效果）"""
        if not self._is_hovered:
            return
        
        self._is_hovered = False
        
        # 停止正在进行的动画
        if self._scale_animation and self._scale_animation.state() == QPropertyAnimation.Running:
            self._scale_animation.stop()
        
        if not self._original_geometry:
            return
        
        # 创建恢复动画（150ms）
        self._scale_animation = QPropertyAnimation(self.widget, b"geometry")
        self._scale_animation.setDuration(self.duration)
        self._scale_animation.setStartValue(self.widget.geometry())
        self._scale_animation.setEndValue(self._original_geometry)
        self._scale_animation.setEasingCurve(AppleAnimation.EASE_OUT)
        self._scale_animation.start()
        
        # 恢复阴影（LIGHT）
        if self.enable_shadow and self._shadow:
            self._shadow.setBlurRadius(8)
            self._shadow.setYOffset(2)
            self._shadow.setColor(QColor(0, 0, 0, 25))  # rgba(0,0,0,0.1)
        
        self.logger.debug(f"卡片悬停离开: {self.widget.__class__.__name__}")
    
    def set_enabled(self, enabled: bool):
        """启用或禁用悬停效果
        
        Args:
            enabled: True启用，False禁用
        """
        if enabled:
            self.widget.installEventFilter(self)
        else:
            self.widget.removeEventFilter(self)
            # 恢复原始状态
            if self._is_hovered:
                self._on_hover_leave()


def apply_card_hover_effect(
    widget: QWidget,
    scale: float = AppleAnimation.HOVER_SCALE,
    duration: int = AppleAnimation.FAST,
    enable_shadow: bool = True
) -> AppleCardHoverEffect:
    """为卡片组件应用悬停效果（便捷函数）
    
    Args:
        widget: 目标卡片组件
        scale: 悬停放大比例（默认1.02）
        duration: 动画时长（毫秒，默认150ms）
        enable_shadow: 是否启用阴影效果（默认True）
    
    Returns:
        AppleCardHoverEffect对象
    
    使用示例:
        card = MyCardWidget()
        hover_effect = apply_card_hover_effect(card)
    
    需求: 3.2
    验证属性: 属性8（卡片悬停效果）
    """
    return AppleCardHoverEffect(widget, scale, duration, enable_shadow)


class AppleCardMixin:
    """Apple风格卡片Mixin类
    
    为卡片组件提供统一的Apple风格特性：
    - 自动应用悬停效果
    - 统一的圆角和阴影
    - 主题适配
    
    使用方法:
        class MyCard(AppleCardMixin, QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self._setup_apple_card()  # 应用Apple风格
    
    需求: 3.2
    验证属性: 属性8（卡片悬停效果）, 属性13（圆角一致性）
    """
    
    def _setup_apple_card(
        self,
        radius: int = 16,
        enable_hover: bool = True,
        enable_shadow: bool = True
    ):
        """设置Apple风格卡片特性
        
        Args:
            radius: 圆角半径（默认16px）
            enable_hover: 是否启用悬停效果（默认True）
            enable_shadow: 是否启用阴影效果（默认True）
        """
        if not isinstance(self, QWidget):
            raise TypeError("AppleCardMixin只能用于QWidget子类")
        
        # 获取主题
        theme = AppleThemeManager.get_current_theme()
        
        # 应用样式
        self.setStyleSheet(f"""
            {self.__class__.__name__} {{
                background-color: {theme.CARD_BG};
                border-radius: {radius}px;
            }}
        """)
        
        # 应用悬停效果
        if enable_hover:
            self._hover_effect = apply_card_hover_effect(
                self,
                enable_shadow=enable_shadow
            )
        
        # 如果没有悬停效果但需要阴影，单独添加阴影
        elif enable_shadow:
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(8)
            shadow.setXOffset(0)
            shadow.setYOffset(2)
            shadow.setColor(QColor(0, 0, 0, 25))
            self.setGraphicsEffect(shadow)


# 便捷函数：批量应用悬停效果

def apply_hover_to_cards(cards: list, **kwargs):
    """批量为多个卡片应用悬停效果
    
    Args:
        cards: 卡片组件列表
        **kwargs: 传递给apply_card_hover_effect的参数
    
    Returns:
        AppleCardHoverEffect对象列表
    
    使用示例:
        cards = [card1, card2, card3]
        effects = apply_hover_to_cards(cards)
    """
    effects = []
    for card in cards:
        if isinstance(card, QWidget):
            effect = apply_card_hover_effect(card, **kwargs)
            effects.append(effect)
    return effects
