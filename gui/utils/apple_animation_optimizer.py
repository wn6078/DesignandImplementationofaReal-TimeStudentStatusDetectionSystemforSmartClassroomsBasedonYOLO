"""
Apple风格动画优化器

提供动画性能优化、批量动画管理和自动降级功能。

设计参考: design.md 动画系统章节
需求: requirements.md 需求3.6, 3.8, 18.1
"""

from PyQt5.QtCore import QObject, QPropertyAnimation, QParallelAnimationGroup, QSequentialAnimationGroup
from PyQt5.QtCore import pyqtSignal, QTimer, QEasingCurve
from PyQt5.QtWidgets import QWidget, QGraphicsEffect
from typing import List, Optional, Dict, Any
import weakref


class AnimationQuality:
    """动画质量级别"""
    HIGH = "high"      # 高质量（60fps，所有效果）
    MEDIUM = "medium"  # 中等质量（45fps，减少效果）
    LOW = "low"        # 低质量（30fps，最小效果）
    MINIMAL = "minimal"  # 最小质量（禁用大部分动画）


class AppleAnimationOptimizer(QObject):
    """
    Apple风格动画优化器
    
    功能:
    - 动画池管理（限制同时运行的动画数量）
    - 自动质量降级（性能不足时）
    - 动画批处理（减少重绘次数）
    - GPU加速优化
    - 动画优先级管理
    
    使用示例:
    ```python
    optimizer = AppleAnimationOptimizer()
    optimizer.set_quality(AnimationQuality.HIGH)
    
    # 注册动画
    animation = QPropertyAnimation(widget, b"pos")
    optimizer.register_animation(animation, priority=1)
    animation.start()
    ```
    """
    
    # 信号
    quality_changed = pyqtSignal(str)  # 质量级别变化
    animation_count_changed = pyqtSignal(int)  # 活动动画数量变化
    
    # 配置
    MAX_CONCURRENT_ANIMATIONS = {
        AnimationQuality.HIGH: 10,
        AnimationQuality.MEDIUM: 6,
        AnimationQuality.LOW: 3,
        AnimationQuality.MINIMAL: 1
    }
    
    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        
        # 动画管理
        self._active_animations: List[weakref.ref] = []
        self._queued_animations: List[tuple] = []  # (animation, priority)
        self._quality = AnimationQuality.HIGH
        
        # 性能监控
        self._performance_monitor = None
        self._auto_quality_enabled = True
        
        # 清理定时器
        self._cleanup_timer = QTimer()
        self._cleanup_timer.timeout.connect(self._cleanup_finished_animations)
        self._cleanup_timer.start(1000)  # 每秒清理一次
        
    def set_quality(self, quality: str):
        """设置动画质量"""
        if quality == self._quality:
            return
            
        old_quality = self._quality
        self._quality = quality
        self.quality_changed.emit(quality)
        
        # 如果降低质量，可能需要停止一些动画
        if self._get_max_animations(quality) < self._get_max_animations(old_quality):
            self._enforce_animation_limit()
            
    def get_quality(self) -> str:
        """获取当前质量级别"""
        return self._quality
        
    def enable_auto_quality(self, enabled: bool):
        """启用自动质量调整"""
        self._auto_quality_enabled = enabled
        
    def set_performance_monitor(self, monitor):
        """设置性能监控器"""
        self._performance_monitor = monitor
        if monitor:
            monitor.fps_updated.connect(self._on_fps_updated)
            
    def register_animation(self, animation: QPropertyAnimation, priority: int = 0):
        """
        注册动画
        
        Args:
            animation: 动画对象
            priority: 优先级（数字越大优先级越高）
        """
        # 检查是否超过限制
        max_animations = self._get_max_animations(self._quality)
        active_count = self._get_active_count()
        
        if active_count >= max_animations:
            # 加入队列
            self._queued_animations.append((animation, priority))
            self._queued_animations.sort(key=lambda x: x[1], reverse=True)
        else:
            # 直接启动
            self._start_animation(animation)
            
    def _start_animation(self, animation: QPropertyAnimation):
        """启动动画"""
        # 添加到活动列表
        self._active_animations.append(weakref.ref(animation))
        
        # 连接完成信号
        animation.finished.connect(self._on_animation_finished)
        
        # 优化动画设置
        self._optimize_animation(animation)
        
        # 更新计数
        self.animation_count_changed.emit(self._get_active_count())
        
    def _optimize_animation(self, animation: QPropertyAnimation):
        """优化动画设置"""
        if self._quality == AnimationQuality.MINIMAL:
            # 最小质量：禁用动画，直接跳到结束状态
            animation.setDuration(0)
        elif self._quality == AnimationQuality.LOW:
            # 低质量：减少动画时长
            duration = animation.duration()
            animation.setDuration(int(duration * 0.5))
        elif self._quality == AnimationQuality.MEDIUM:
            # 中等质量：使用更简单的缓动函数
            animation.setEasingCurve(QEasingCurve.Linear)
            
    def _on_animation_finished(self):
        """动画完成回调"""
        # 从队列启动下一个动画
        if self._queued_animations:
            next_animation, _ = self._queued_animations.pop(0)
            self._start_animation(next_animation)
            
    def _cleanup_finished_animations(self):
        """清理已完成的动画"""
        # 移除已销毁的动画引用
        self._active_animations = [
            ref for ref in self._active_animations
            if ref() is not None and ref().state() != QPropertyAnimation.Stopped
        ]
        
        # 更新计数
        self.animation_count_changed.emit(self._get_active_count())
        
    def _enforce_animation_limit(self):
        """强制执行动画数量限制"""
        max_animations = self._get_max_animations(self._quality)
        active_count = self._get_active_count()
        
        if active_count <= max_animations:
            return
            
        # 停止低优先级的动画
        # 注意：这里简化处理，实际应该根据优先级停止
        excess = active_count - max_animations
        for i in range(excess):
            if i < len(self._active_animations):
                ref = self._active_animations[i]
                animation = ref()
                if animation:
                    animation.stop()
                    
    def _get_active_count(self) -> int:
        """获取活动动画数量"""
        return len([ref for ref in self._active_animations if ref() is not None])
        
    def _get_max_animations(self, quality: str) -> int:
        """获取指定质量级别的最大动画数"""
        return self.MAX_CONCURRENT_ANIMATIONS.get(quality, 10)
        
    def _on_fps_updated(self, fps: float):
        """FPS更新回调"""
        if not self._auto_quality_enabled:
            return
            
        # 根据FPS自动调整质量
        if fps < 30:
            self.set_quality(AnimationQuality.MINIMAL)
        elif fps < 40:
            self.set_quality(AnimationQuality.LOW)
        elif fps < 50:
            self.set_quality(AnimationQuality.MEDIUM)
        else:
            self.set_quality(AnimationQuality.HIGH)
            
    def get_active_count(self) -> int:
        """获取活动动画数量（公开接口）"""
        return self._get_active_count()
        
    def clear_queue(self):
        """清空动画队列"""
        self._queued_animations.clear()
        
    def stop_all_animations(self):
        """停止所有动画"""
        for ref in self._active_animations:
            animation = ref()
            if animation:
                animation.stop()
        self._active_animations.clear()
        self._queued_animations.clear()


class OptimizedAnimationGroup:
    """
    优化的动画组
    
    提供批量动画管理，减少重绘次数。
    """
    
    @staticmethod
    def create_parallel_group(animations: List[QPropertyAnimation]) -> QParallelAnimationGroup:
        """创建并行动画组"""
        group = QParallelAnimationGroup()
        for animation in animations:
            group.addAnimation(animation)
        return group
        
    @staticmethod
    def create_sequential_group(animations: List[QPropertyAnimation]) -> QSequentialAnimationGroup:
        """创建顺序动画组"""
        group = QSequentialAnimationGroup()
        for animation in animations:
            group.addAnimation(animation)
        return group


class GraphicsEffectOptimizer:
    """
    图形效果优化器
    
    优化QGraphicsEffect的使用，减少性能开销。
    """
    
    @staticmethod
    def optimize_blur_effect(effect: QGraphicsEffect, quality: str):
        """优化模糊效果"""
        if quality == AnimationQuality.MINIMAL:
            effect.setEnabled(False)
        elif quality == AnimationQuality.LOW:
            # 降低模糊半径
            if hasattr(effect, 'blurRadius'):
                original_radius = effect.blurRadius()
                effect.setBlurRadius(max(5, original_radius * 0.5))
        elif quality == AnimationQuality.MEDIUM:
            # 中等模糊
            if hasattr(effect, 'blurRadius'):
                original_radius = effect.blurRadius()
                effect.setBlurRadius(max(10, original_radius * 0.75))
                
    @staticmethod
    def optimize_shadow_effect(effect: QGraphicsEffect, quality: str):
        """优化阴影效果"""
        if quality == AnimationQuality.MINIMAL:
            effect.setEnabled(False)
        elif quality == AnimationQuality.LOW:
            # 降低阴影模糊
            if hasattr(effect, 'blurRadius'):
                effect.setBlurRadius(5)


# 全局动画优化器实例
_global_optimizer: Optional[AppleAnimationOptimizer] = None


def get_global_optimizer() -> AppleAnimationOptimizer:
    """获取全局动画优化器"""
    global _global_optimizer
    if _global_optimizer is None:
        _global_optimizer = AppleAnimationOptimizer()
    return _global_optimizer


def create_optimized_animation(
    widget: QWidget,
    property_name: bytes,
    start_value: Any,
    end_value: Any,
    duration: int,
    easing: QEasingCurve.Type = QEasingCurve.OutCubic,
    priority: int = 0
) -> QPropertyAnimation:
    """
    创建优化的动画
    
    自动注册到全局优化器。
    """
    animation = QPropertyAnimation(widget, property_name)
    animation.setDuration(duration)
    animation.setStartValue(start_value)
    animation.setEndValue(end_value)
    animation.setEasingCurve(easing)
    
    # 注册到优化器
    optimizer = get_global_optimizer()
    optimizer.register_animation(animation, priority)
    
    return animation
