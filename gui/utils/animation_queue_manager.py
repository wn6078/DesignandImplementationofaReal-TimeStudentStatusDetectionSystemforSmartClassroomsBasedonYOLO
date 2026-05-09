"""
AnimationQueueManager - 动画队列管理器

管理并发动画数量，确保性能优化。
限制同时运行的动画数量，避免性能下降。
"""

import logging
from typing import List, Optional
from PyQt5.QtCore import QObject, QPropertyAnimation, pyqtSignal
from collections import deque

# 配置日志
logger = logging.getLogger(__name__)


class AnimationQueueManager(QObject):
    """动画队列管理器
    
    控制并发动画数量，确保UI性能。
    当并发动画数量达到限制时，新动画将被加入队列等待。
    
    特性:
    - 限制并发动画数量（默认10个）
    - 动画队列管理
    - 自动启动队列中的动画
    - 性能监控日志
    """
    
    # 信号
    animation_started = pyqtSignal(QPropertyAnimation)
    animation_finished = pyqtSignal(QPropertyAnimation)
    queue_size_changed = pyqtSignal(int)
    
    # 最大并发动画数量
    MAX_CONCURRENT_ANIMATIONS = 10
    
    def __init__(self, max_concurrent: int = MAX_CONCURRENT_ANIMATIONS):
        """初始化动画队列管理器
        
        Args:
            max_concurrent: 最大并发动画数量（默认10）
        """
        super().__init__()
        self._max_concurrent = max_concurrent
        self._active_animations: List[QPropertyAnimation] = []
        self._animation_queue: deque = deque()
        
        logger.info(f"AnimationQueueManager初始化，最大并发数: {max_concurrent}")
    
    def start_animation(self, animation: QPropertyAnimation, priority: int = 0) -> bool:
        """启动动画
        
        如果当前并发动画数量未达到限制，立即启动动画。
        否则，将动画加入队列等待。
        
        Args:
            animation: 要启动的动画
            priority: 优先级（数值越大优先级越高，默认0）
            
        Returns:
            bool: 是否立即启动（True）或加入队列（False）
        """
        if not animation:
            logger.warning("尝试启动空动画，忽略")
            return False
        
        # 检查是否已经在活动列表或队列中
        if animation in self._active_animations:
            logger.debug("动画已在活动列表中，忽略")
            return True
        
        # 检查并发数量
        if len(self._active_animations) < self._max_concurrent:
            # 立即启动
            self._start_animation_now(animation)
            return True
        else:
            # 加入队列
            self._animation_queue.append((priority, animation))
            # 按优先级排序（优先级高的在前）
            self._animation_queue = deque(sorted(self._animation_queue, key=lambda x: x[0], reverse=True))
            
            queue_size = len(self._animation_queue)
            logger.debug(f"动画加入队列，当前队列大小: {queue_size}")
            self.queue_size_changed.emit(queue_size)
            return False
    
    def _start_animation_now(self, animation: QPropertyAnimation):
        """立即启动动画
        
        Args:
            animation: 要启动的动画
        """
        # 添加到活动列表
        self._active_animations.append(animation)
        
        # 连接完成信号
        animation.finished.connect(lambda: self._on_animation_finished(animation))
        
        # 启动动画
        animation.start()
        
        logger.debug(f"动画启动，当前活动动画数: {len(self._active_animations)}")
        self.animation_started.emit(animation)
    
    def _on_animation_finished(self, animation: QPropertyAnimation):
        """动画完成回调
        
        Args:
            animation: 完成的动画
        """
        # 从活动列表中移除
        if animation in self._active_animations:
            self._active_animations.remove(animation)
        
        logger.debug(f"动画完成，当前活动动画数: {len(self._active_animations)}")
        self.animation_finished.emit(animation)
        
        # 尝试启动队列中的下一个动画
        self._start_next_queued_animation()
    
    def _start_next_queued_animation(self):
        """启动队列中的下一个动画"""
        if self._animation_queue and len(self._active_animations) < self._max_concurrent:
            # 取出队列中的第一个动画（优先级最高）
            priority, animation = self._animation_queue.popleft()
            
            logger.debug(f"从队列启动动画，优先级: {priority}")
            self.queue_size_changed.emit(len(self._animation_queue))
            
            # 启动动画
            self._start_animation_now(animation)
    
    def stop_animation(self, animation: QPropertyAnimation):
        """停止指定动画
        
        Args:
            animation: 要停止的动画
        """
        if animation in self._active_animations:
            animation.stop()
            self._active_animations.remove(animation)
            logger.debug(f"动画已停止，当前活动动画数: {len(self._active_animations)}")
            
            # 尝试启动队列中的下一个动画
            self._start_next_queued_animation()
    
    def stop_all_animations(self):
        """停止所有动画"""
        # 停止所有活动动画
        for animation in self._active_animations[:]:
            animation.stop()
        
        self._active_animations.clear()
        logger.info("所有动画已停止")
        
        # 清空队列
        self._animation_queue.clear()
        self.queue_size_changed.emit(0)
    
    def get_active_count(self) -> int:
        """获取当前活动动画数量
        
        Returns:
            int: 活动动画数量
        """
        return len(self._active_animations)
    
    def get_queue_size(self) -> int:
        """获取队列大小
        
        Returns:
            int: 队列中等待的动画数量
        """
        return len(self._animation_queue)
    
    def set_max_concurrent(self, max_concurrent: int):
        """设置最大并发动画数量
        
        Args:
            max_concurrent: 最大并发数量
        """
        if max_concurrent < 1:
            logger.warning(f"无效的最大并发数: {max_concurrent}，使用默认值10")
            max_concurrent = 10
        
        old_max = self._max_concurrent
        self._max_concurrent = max_concurrent
        
        logger.info(f"更新最大并发数: {old_max} -> {max_concurrent}")
        
        # 如果新的限制更大，尝试启动队列中的动画
        if max_concurrent > old_max:
            while len(self._active_animations) < max_concurrent and self._animation_queue:
                self._start_next_queued_animation()
    
    def get_max_concurrent(self) -> int:
        """获取最大并发动画数量
        
        Returns:
            int: 最大并发数量
        """
        return self._max_concurrent
    
    def clear_queue(self):
        """清空动画队列（不影响正在运行的动画）"""
        queue_size = len(self._animation_queue)
        self._animation_queue.clear()
        
        if queue_size > 0:
            logger.info(f"清空动画队列，移除 {queue_size} 个等待动画")
            self.queue_size_changed.emit(0)


# 全局单例
_global_animation_manager: Optional[AnimationQueueManager] = None


def get_animation_manager() -> AnimationQueueManager:
    """获取全局动画管理器单例
    
    Returns:
        AnimationQueueManager: 全局动画管理器实例
    """
    global _global_animation_manager
    
    if _global_animation_manager is None:
        _global_animation_manager = AnimationQueueManager()
        logger.info("创建全局动画管理器单例")
    
    return _global_animation_manager
