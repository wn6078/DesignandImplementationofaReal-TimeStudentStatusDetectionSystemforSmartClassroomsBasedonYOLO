"""
事件总线系统
实现发布-订阅模式的事件通信机制
"""

from typing import Callable, List, Dict, Any, Optional, Set
from dataclasses import dataclass, field
from threading import Lock, RLock
import asyncio
import time
import threading
import logging
from collections import deque
from enum import Enum


class EventPriority(Enum):
    """事件优先级"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class Event:
    """事件数据结构"""
    type: str
    data: Any
    timestamp: float = field(default_factory=time.time)
    source: Optional[str] = None
    priority: EventPriority = EventPriority.NORMAL
    correlation_id: Optional[str] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()


@dataclass
class EventSubscription:
    """事件订阅信息"""
    callback: Callable[[Event], Any]
    event_type: str
    is_async: bool = False
    filter_func: Optional[Callable[[Event], bool]] = None
    priority: int = 0  # 订阅者优先级，数值越大优先级越高


class EventFilter:
    """事件过滤器"""
    
    def __init__(self):
        self._filters: Dict[str, List[Callable[[Event], bool]]] = {}
    
    def add_filter(self, event_type: str, filter_func: Callable[[Event], bool]) -> None:
        """添加事件过滤器"""
        if event_type not in self._filters:
            self._filters[event_type] = []
        self._filters[event_type].append(filter_func)
    
    def should_process(self, event: Event) -> bool:
        """检查事件是否应该被处理"""
        filters = self._filters.get(event.type, [])
        return all(f(event) for f in filters)


class EventHistory:
    """事件历史记录"""
    
    def __init__(self, max_size: int = 1000):
        self.max_size = max_size
        self._history: deque = deque(maxlen=max_size)
        self._lock = Lock()
    
    def add_event(self, event: Event) -> None:
        """添加事件到历史记录"""
        with self._lock:
            self._history.append(event)
    
    def get_events(self, event_type: Optional[str] = None, 
                   since: Optional[float] = None,
                   limit: Optional[int] = None) -> List[Event]:
        """获取历史事件"""
        with self._lock:
            events = list(self._history)
        
        # 按事件类型过滤
        if event_type:
            events = [e for e in events if e.type == event_type]
        
        # 按时间过滤
        if since:
            events = [e for e in events if e.timestamp >= since]
        
        # 限制数量
        if limit:
            events = events[-limit:]
        
        return events
    
    def clear(self) -> None:
        """清空历史记录"""
        with self._lock:
            self._history.clear()


class EventBus:
    """事件总线 - 支持同步和异步事件处理"""
    
    def __init__(self, enable_history: bool = True, history_size: int = 1000):
        """初始化事件总线
        
        Args:
            enable_history: 是否启用事件历史记录
            history_size: 历史记录最大大小
        """
        self._sync_subscriptions: Dict[str, List[EventSubscription]] = {}
        self._async_subscriptions: Dict[str, List[EventSubscription]] = {}
        self._global_subscriptions: List[EventSubscription] = []  # 全局订阅者
        
        self._lock = RLock()
        self._event_filter = EventFilter()
        self._event_history = EventHistory(history_size) if enable_history else None
        
        # 错误处理
        self._error_handlers: List[Callable[[Exception, Event], None]] = []
        self._logger = logging.getLogger(__name__)
        
        # 统计信息
        self._stats = {
            'events_published': 0,
            'events_processed': 0,
            'errors_count': 0,
            'subscribers_count': 0
        }
    
    def subscribe(self, event_type: str, callback: Callable[[Event], Any],
                 async_handler: bool = False,
                 filter_func: Optional[Callable[[Event], bool]] = None,
                 priority: int = 0) -> str:
        """订阅事件
        
        Args:
            event_type: 事件类型，支持通配符 "*" 表示所有事件
            callback: 回调函数
            async_handler: 是否异步处理
            filter_func: 事件过滤函数
            priority: 订阅者优先级
            
        Returns:
            str: 订阅ID，用于取消订阅
        """
        subscription = EventSubscription(
            callback=callback,
            event_type=event_type,
            is_async=async_handler,
            filter_func=filter_func,
            priority=priority
        )
        
        subscription_id = f"{event_type}_{id(callback)}_{time.time()}"
        
        with self._lock:
            if event_type == "*":
                # 全局订阅
                self._global_subscriptions.append(subscription)
            else:
                # 特定事件类型订阅
                if async_handler:
                    if event_type not in self._async_subscriptions:
                        self._async_subscriptions[event_type] = []
                    self._async_subscriptions[event_type].append(subscription)
                else:
                    if event_type not in self._sync_subscriptions:
                        self._sync_subscriptions[event_type] = []
                    self._sync_subscriptions[event_type].append(subscription)
            
            # 按优先级排序
            self._sort_subscriptions()
            self._stats['subscribers_count'] += 1
        
        return subscription_id
    
    def unsubscribe(self, event_type: str, callback: Callable) -> bool:
        """取消订阅
        
        Args:
            event_type: 事件类型
            callback: 回调函数
            
        Returns:
            bool: 是否成功取消订阅
        """
        with self._lock:
            removed = False
            
            # 从同步订阅中移除
            if event_type in self._sync_subscriptions:
                original_count = len(self._sync_subscriptions[event_type])
                self._sync_subscriptions[event_type] = [
                    sub for sub in self._sync_subscriptions[event_type]
                    if sub.callback != callback
                ]
                removed = len(self._sync_subscriptions[event_type]) < original_count
            
            # 从异步订阅中移除
            if event_type in self._async_subscriptions:
                original_count = len(self._async_subscriptions[event_type])
                self._async_subscriptions[event_type] = [
                    sub for sub in self._async_subscriptions[event_type]
                    if sub.callback != callback
                ]
                removed = removed or len(self._async_subscriptions[event_type]) < original_count
            
            # 从全局订阅中移除
            original_count = len(self._global_subscriptions)
            self._global_subscriptions = [
                sub for sub in self._global_subscriptions
                if sub.callback != callback
            ]
            removed = removed or len(self._global_subscriptions) < original_count
            
            if removed:
                self._stats['subscribers_count'] -= 1
            
            return removed
    
    def publish(self, event: Event) -> None:
        """发布事件（同步）
        
        Args:
            event: 要发布的事件
        """
        # 记录事件历史
        if self._event_history:
            self._event_history.add_event(event)
        
        # 应用事件过滤器
        if not self._event_filter.should_process(event):
            return
        
        self._stats['events_published'] += 1
        
        # 获取订阅者
        subscriptions = self._get_subscriptions_for_event(event, async_handler=False)
        
        # 同步处理事件
        for subscription in subscriptions:
            try:
                if subscription.filter_func is None or subscription.filter_func(event):
                    subscription.callback(event)
                    self._stats['events_processed'] += 1
            except Exception as e:
                self._handle_error(e, event)
    
    async def publish_async(self, event: Event) -> None:
        """发布事件（异步）
        
        Args:
            event: 要发布的事件
        """
        # 记录事件历史
        if self._event_history:
            self._event_history.add_event(event)
        
        # 应用事件过滤器
        if not self._event_filter.should_process(event):
            return
        
        self._stats['events_published'] += 1
        
        # 获取异步订阅者
        subscriptions = self._get_subscriptions_for_event(event, async_handler=True)
        
        # 创建异步任务
        tasks = []
        for subscription in subscriptions:
            if subscription.filter_func is None or subscription.filter_func(event):
                task = asyncio.create_task(self._handle_async_callback(subscription.callback, event))
                tasks.append(task)
        
        # 等待所有任务完成
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for result in results:
                if isinstance(result, Exception):
                    self._handle_error(result, event)
                else:
                    self._stats['events_processed'] += 1
    
    def publish_and_wait(self, event: Event, timeout: Optional[float] = None) -> List[Any]:
        """发布事件并等待所有处理完成
        
        Args:
            event: 要发布的事件
            timeout: 超时时间（秒）
            
        Returns:
            List[Any]: 所有处理结果
        """
        # 同步处理
        self.publish(event)
        
        # 异步处理
        if asyncio.get_event_loop().is_running():
            # 如果已在事件循环中，创建新任务
            future = asyncio.create_task(self.publish_async(event))
            return [future]
        else:
            # 创建新的事件循环
            return asyncio.run(self.publish_async(event))
    
    def add_event_filter(self, event_type: str, filter_func: Callable[[Event], bool]) -> None:
        """添加事件过滤器
        
        Args:
            event_type: 事件类型
            filter_func: 过滤函数
        """
        self._event_filter.add_filter(event_type, filter_func)
    
    def add_error_handler(self, handler: Callable[[Exception, Event], None]) -> None:
        """添加错误处理器
        
        Args:
            handler: 错误处理函数
        """
        self._error_handlers.append(handler)
    
    def get_event_history(self, event_type: Optional[str] = None,
                         since: Optional[float] = None,
                         limit: Optional[int] = None) -> List[Event]:
        """获取事件历史
        
        Args:
            event_type: 事件类型过滤
            since: 时间戳过滤
            limit: 数量限制
            
        Returns:
            List[Event]: 历史事件列表
        """
        if not self._event_history:
            return []
        
        return self._event_history.get_events(event_type, since, limit)
    
    def replay_events(self, events: List[Event]) -> None:
        """重放事件
        
        Args:
            events: 要重放的事件列表
        """
        for event in events:
            self.publish(event)
    
    def clear_history(self) -> None:
        """清空事件历史"""
        if self._event_history:
            self._event_history.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        with self._lock:
            return self._stats.copy()
    
    def _get_subscriptions_for_event(self, event: Event, async_handler: bool) -> List[EventSubscription]:
        """获取事件的订阅者
        
        Args:
            event: 事件
            async_handler: 是否获取异步处理器
            
        Returns:
            List[EventSubscription]: 订阅者列表
        """
        subscriptions = []
        
        with self._lock:
            # 获取特定事件类型的订阅者
            if async_handler:
                subscriptions.extend(self._async_subscriptions.get(event.type, []))
            else:
                subscriptions.extend(self._sync_subscriptions.get(event.type, []))
            
            # 添加全局订阅者
            for sub in self._global_subscriptions:
                if sub.is_async == async_handler:
                    subscriptions.append(sub)
        
        return subscriptions
    
    def _sort_subscriptions(self) -> None:
        """按优先级排序订阅者"""
        for subscriptions in self._sync_subscriptions.values():
            subscriptions.sort(key=lambda x: x.priority, reverse=True)
        
        for subscriptions in self._async_subscriptions.values():
            subscriptions.sort(key=lambda x: x.priority, reverse=True)
        
        self._global_subscriptions.sort(key=lambda x: x.priority, reverse=True)
    
    async def _handle_async_callback(self, callback: Callable, event: Event) -> Any:
        """处理异步回调
        
        Args:
            callback: 回调函数
            event: 事件
            
        Returns:
            Any: 回调结果
        """
        if asyncio.iscoroutinefunction(callback):
            return await callback(event)
        else:
            # 在线程池中执行同步回调
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, callback, event)
    
    def _handle_error(self, error: Exception, event: Event) -> None:
        """处理错误
        
        Args:
            error: 异常
            event: 相关事件
        """
        self._stats['errors_count'] += 1
        
        # 调用错误处理器
        for handler in self._error_handlers:
            try:
                handler(error, event)
            except Exception as e:
                self._logger.error(f"Error in error handler: {e}")
        
        # 记录日志
        self._logger.error(f"Error processing event {event.type}: {error}")


# 全局事件总线实例
_global_event_bus: Optional[EventBus] = None


def get_global_event_bus() -> EventBus:
    """获取全局事件总线实例
    
    Returns:
        EventBus: 全局事件总线
    """
    global _global_event_bus
    if _global_event_bus is None:
        _global_event_bus = EventBus()
    return _global_event_bus


def set_global_event_bus(event_bus: EventBus) -> None:
    """设置全局事件总线实例
    
    Args:
        event_bus: 事件总线实例
    """
    global _global_event_bus
    _global_event_bus = event_bus