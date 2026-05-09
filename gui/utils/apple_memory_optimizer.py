"""
Apple风格内存优化器

提供图表数据缓存、组件延迟加载、大数据渲染优化和自动内存清理功能。

设计参考: design.md 性能优化章节
需求: requirements.md 需求18.6, 18.7, 18.8
"""

from PyQt5.QtCore import QObject, QTimer, pyqtSignal
from PyQt5.QtWidgets import QWidget
from typing import Any, Optional, Dict, List, Callable
from collections import OrderedDict
import sys
import gc
import weakref


class LRUCache:
    """
    LRU（最近最少使用）缓存
    
    用于缓存图表数据，自动淘汰最久未使用的数据。
    """
    
    def __init__(self, capacity: int = 100):
        """
        初始化LRU缓存
        
        Args:
            capacity: 缓存容量（条目数）
        """
        self._capacity = capacity
        self._cache: OrderedDict = OrderedDict()
        self._hits = 0
        self._misses = 0
        
    def get(self, key: str) -> Optional[Any]:
        """获取缓存数据"""
        if key in self._cache:
            # 移到末尾（最近使用）
            self._cache.move_to_end(key)
            self._hits += 1
            return self._cache[key]
        else:
            self._misses += 1
            return None
            
    def put(self, key: str, value: Any):
        """存入缓存数据"""
        if key in self._cache:
            # 更新并移到末尾
            self._cache.move_to_end(key)
        else:
            # 检查容量
            if len(self._cache) >= self._capacity:
                # 移除最久未使用的项
                self._cache.popitem(last=False)
        
        self._cache[key] = value
        
    def clear(self):
        """清空缓存"""
        self._cache.clear()
        
    def size(self) -> int:
        """获取当前缓存大小"""
        return len(self._cache)
        
    def get_hit_rate(self) -> float:
        """获取缓存命中率"""
        total = self._hits + self._misses
        if total == 0:
            return 0.0
        return self._hits / total
        
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息"""
        return {
            'size': len(self._cache),
            'capacity': self._capacity,
            'hits': self._hits,
            'misses': self._misses,
            'hit_rate': self.get_hit_rate()
        }


class ChartDataCache:
    """
    图表数据缓存管理器
    
    专门用于缓存图表数据，支持多种缓存策略。
    """
    
    def __init__(self, capacity: int = 50):
        self._cache = LRUCache(capacity)
        
    def get_pie_chart_data(self, key: str) -> Optional[Dict]:
        """获取饼图数据"""
        return self._cache.get(f"pie_{key}")
        
    def put_pie_chart_data(self, key: str, data: Dict):
        """缓存饼图数据"""
        self._cache.put(f"pie_{key}", data)
        
    def get_line_chart_data(self, key: str) -> Optional[List]:
        """获取折线图数据"""
        return self._cache.get(f"line_{key}")
        
    def put_line_chart_data(self, key: str, data: List):
        """缓存折线图数据"""
        self._cache.put(f"line_{key}", data)
        
    def clear(self):
        """清空所有缓存"""
        self._cache.clear()
        
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计"""
        return self._cache.get_stats()


class LazyLoadManager:
    """
    延迟加载管理器
    
    管理组件的延迟加载，仅在需要时才创建和初始化组件。
    """
    
    def __init__(self):
        self._factories: Dict[str, Callable] = {}
        self._instances: Dict[str, weakref.ref] = {}
        
    def register(self, name: str, factory: Callable):
        """
        注册组件工厂
        
        Args:
            name: 组件名称
            factory: 创建组件的工厂函数
        """
        self._factories[name] = factory
        
    def get(self, name: str) -> Optional[Any]:
        """
        获取组件实例（延迟创建）
        
        Args:
            name: 组件名称
            
        Returns:
            组件实例，如果不存在则返回None
        """
        # 检查是否已创建
        if name in self._instances:
            instance = self._instances[name]()
            if instance is not None:
                return instance
                
        # 延迟创建
        if name in self._factories:
            instance = self._factories[name]()
            self._instances[name] = weakref.ref(instance)
            return instance
            
        return None
        
    def preload(self, name: str):
        """预加载组件"""
        self.get(name)
        
    def unload(self, name: str):
        """卸载组件"""
        if name in self._instances:
            del self._instances[name]
            
    def clear(self):
        """清空所有实例"""
        self._instances.clear()


class DataPaginator:
    """
    数据分页器
    
    用于大数据集的分页渲染，避免一次性渲染过多数据。
    """
    
    def __init__(self, data: List[Any], page_size: int = 100):
        """
        初始化分页器
        
        Args:
            data: 完整数据集
            page_size: 每页大小
        """
        self._data = data
        self._page_size = page_size
        self._current_page = 0
        
    def get_page(self, page: int) -> List[Any]:
        """获取指定页的数据"""
        start = page * self._page_size
        end = start + self._page_size
        return self._data[start:end]
        
    def get_current_page(self) -> List[Any]:
        """获取当前页数据"""
        return self.get_page(self._current_page)
        
    def next_page(self) -> Optional[List[Any]]:
        """获取下一页数据"""
        if self.has_next():
            self._current_page += 1
            return self.get_current_page()
        return None
        
    def prev_page(self) -> Optional[List[Any]]:
        """获取上一页数据"""
        if self.has_prev():
            self._current_page -= 1
            return self.get_current_page()
        return None
        
    def has_next(self) -> bool:
        """是否有下一页"""
        return (self._current_page + 1) * self._page_size < len(self._data)
        
    def has_prev(self) -> bool:
        """是否有上一页"""
        return self._current_page > 0
        
    def get_total_pages(self) -> int:
        """获取总页数"""
        return (len(self._data) + self._page_size - 1) // self._page_size
        
    def reset(self):
        """重置到第一页"""
        self._current_page = 0


class AppleMemoryOptimizer(QObject):
    """
    Apple风格内存优化器
    
    功能:
    - 监控内存使用
    - 自动清理缓存（超过80%时）
    - 图表数据缓存管理
    - 组件延迟加载
    - 大数据分页渲染
    
    使用示例:
    ```python
    optimizer = AppleMemoryOptimizer()
    optimizer.memory_warning.connect(self.on_memory_warning)
    optimizer.start_monitoring()
    
    # 使用缓存
    cache = optimizer.get_chart_cache()
    cache.put_pie_chart_data("classroom_overview", data)
    ```
    """
    
    # 信号
    memory_warning = pyqtSignal(str)  # 内存警告
    memory_cleaned = pyqtSignal(int)  # 内存清理（释放的字节数）
    
    # 内存阈值（百分比）
    WARNING_THRESHOLD = 80
    CRITICAL_THRESHOLD = 90
    
    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        
        # 图表数据缓存
        self._chart_cache = ChartDataCache()
        
        # 延迟加载管理器
        self._lazy_loader = LazyLoadManager()
        
        # 内存监控定时器
        self._monitor_timer = QTimer()
        self._monitor_timer.timeout.connect(self._check_memory)
        
        # 自动清理标志
        self._auto_cleanup_enabled = True
        
    def start_monitoring(self, interval: int = 5000):
        """
        开始内存监控
        
        Args:
            interval: 监控间隔（毫秒）
        """
        self._monitor_timer.start(interval)
        
    def stop_monitoring(self):
        """停止内存监控"""
        self._monitor_timer.stop()
        
    def get_chart_cache(self) -> ChartDataCache:
        """获取图表数据缓存"""
        return self._chart_cache
        
    def get_lazy_loader(self) -> LazyLoadManager:
        """获取延迟加载管理器"""
        return self._lazy_loader
        
    def enable_auto_cleanup(self, enabled: bool):
        """启用自动清理"""
        self._auto_cleanup_enabled = enabled
        
    def _check_memory(self):
        """检查内存使用"""
        try:
            import psutil
            process = psutil.Process()
            memory_info = process.memory_info()
            memory_percent = process.memory_percent()
            
            # 检查是否超过阈值
            if memory_percent >= self.CRITICAL_THRESHOLD:
                self.memory_warning.emit(
                    f"内存使用严重: {memory_percent:.1f}% "
                    f"({memory_info.rss / 1024 / 1024:.1f} MB)"
                )
                if self._auto_cleanup_enabled:
                    self._aggressive_cleanup()
                    
            elif memory_percent >= self.WARNING_THRESHOLD:
                self.memory_warning.emit(
                    f"内存使用警告: {memory_percent:.1f}% "
                    f"({memory_info.rss / 1024 / 1024:.1f} MB)"
                )
                if self._auto_cleanup_enabled:
                    self._gentle_cleanup()
                    
        except ImportError:
            # psutil不可用，使用sys.getsizeof估算
            pass
            
    def _gentle_cleanup(self):
        """温和清理（清理部分缓存）"""
        # 清理图表缓存的一半
        cache_size = self._chart_cache._cache.size()
        if cache_size > 10:
            # 清理最旧的一半
            for _ in range(cache_size // 2):
                self._chart_cache._cache._cache.popitem(last=False)
                
        # 运行垃圾回收
        collected = gc.collect()
        self.memory_cleaned.emit(collected)
        
    def _aggressive_cleanup(self):
        """激进清理（清理所有缓存）"""
        # 清空所有缓存
        self._chart_cache.clear()
        
        # 清空延迟加载实例
        self._lazy_loader.clear()
        
        # 强制垃圾回收
        gc.collect()
        gc.collect()  # 运行两次以清理循环引用
        
        self.memory_cleaned.emit(0)
        
    def manual_cleanup(self):
        """手动清理"""
        self._gentle_cleanup()
        
    def get_memory_stats(self) -> Dict[str, Any]:
        """获取内存统计信息"""
        stats = {
            'chart_cache': self._chart_cache.get_stats(),
        }
        
        try:
            import psutil
            process = psutil.Process()
            memory_info = process.memory_info()
            stats['memory_usage'] = {
                'rss': memory_info.rss,
                'vms': memory_info.vms,
                'percent': process.memory_percent()
            }
        except ImportError:
            pass
            
        return stats


class VirtualListModel:
    """
    虚拟列表模型
    
    用于大数据列表的虚拟渲染，仅渲染可见项。
    """
    
    def __init__(self, data: List[Any], item_height: int = 50):
        """
        初始化虚拟列表
        
        Args:
            data: 完整数据集
            item_height: 每项高度（像素）
        """
        self._data = data
        self._item_height = item_height
        
    def get_visible_items(self, scroll_pos: int, viewport_height: int) -> List[tuple]:
        """
        获取可见项
        
        Args:
            scroll_pos: 滚动位置
            viewport_height: 视口高度
            
        Returns:
            [(index, item), ...] 可见项列表
        """
        start_index = max(0, scroll_pos // self._item_height)
        end_index = min(
            len(self._data),
            (scroll_pos + viewport_height) // self._item_height + 1
        )
        
        return [
            (i, self._data[i])
            for i in range(start_index, end_index)
        ]
        
    def get_total_height(self) -> int:
        """获取总高度"""
        return len(self._data) * self._item_height
        
    def get_item_position(self, index: int) -> int:
        """获取项的位置"""
        return index * self._item_height


# 全局内存优化器实例
_global_optimizer: Optional[AppleMemoryOptimizer] = None


def get_global_memory_optimizer() -> AppleMemoryOptimizer:
    """获取全局内存优化器"""
    global _global_optimizer
    if _global_optimizer is None:
        _global_optimizer = AppleMemoryOptimizer()
        _global_optimizer.start_monitoring()
    return _global_optimizer
