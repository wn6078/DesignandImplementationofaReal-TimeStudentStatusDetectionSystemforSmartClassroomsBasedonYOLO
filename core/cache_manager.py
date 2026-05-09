# -*- coding: utf-8 -*-
"""
缓存管理器 - 智能多级缓存系统

实现内存和磁盘的多级缓存策略，支持LRU淘汰算法、缓存预热和一致性保证。
用于优化帧检测结果的缓存，提升系统性能。
"""

import os
import hashlib
import pickle
import time
import threading
from typing import Any, Optional, Dict, List, Tuple, Callable
from collections import OrderedDict
from dataclasses import dataclass, field
import numpy as np

from utils.log_manager import LogManager


@dataclass
class CacheStats:
    """缓存统计信息"""
    memory_hits: int = 0
    disk_hits: int = 0
    misses: int = 0
    evictions: int = 0
    total_requests: int = 0
    hit_rate: float = 0.0
    memory_cache_size: int = 0
    disk_cache_size_mb: float = 0.0


class LRUCache:
    """LRU缓存实现 - 线程安全"""
    
    def __init__(self, max_size: int):
        """
        初始化LRU缓存
        
        Args:
            max_size: 最大缓存项数量
        """
        self.max_size = max_size
        self._cache: OrderedDict = OrderedDict()
        self._lock = threading.RLock()
        self._access_times: Dict[str, float] = {}
    
    def get(self, key: str) -> Optional[Any]:
        """
        获取缓存项
        
        Args:
            key: 缓存键
            
        Returns:
            缓存值，如果不存在返回None
        """
        with self._lock:
            if key in self._cache:
                # 移动到末尾（最近使用）
                value = self._cache.pop(key)
                self._cache[key] = value
                self._access_times[key] = time.time()
                return value
            return None
    
    def put(self, key: str, value: Any) -> None:
        """
        添加缓存项
        
        Args:
            key: 缓存键
            value: 缓存值
        """
        with self._lock:
            current_time = time.time()
            
            if key in self._cache:
                # 更新现有项
                self._cache.pop(key)
            elif len(self._cache) >= self.max_size:
                # 移除最久未使用的项
                oldest_key, _ = self._cache.popitem(last=False)
                if oldest_key in self._access_times:
                    del self._access_times[oldest_key]
            
            self._cache[key] = value
            self._access_times[key] = current_time
    
    def remove(self, key: str) -> bool:
        """
        移除缓存项
        
        Args:
            key: 缓存键
            
        Returns:
            True如果成功移除，False如果键不存在
        """
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                if key in self._access_times:
                    del self._access_times[key]
                return True
            return False
    
    def clear(self) -> None:
        """清空缓存"""
        with self._lock:
            self._cache.clear()
            self._access_times.clear()
    
    def size(self) -> int:
        """获取缓存大小"""
        with self._lock:
            return len(self._cache)
    
    def keys(self) -> List[str]:
        """获取所有缓存键"""
        with self._lock:
            return list(self._cache.keys())
    
    def get_lru_items(self, count: int) -> List[str]:
        """
        获取最近最少使用的项
        
        Args:
            count: 要获取的项数量
            
        Returns:
            最近最少使用的键列表
        """
        with self._lock:
            # 按访问时间排序，返回最旧的项
            sorted_items = sorted(
                self._access_times.items(),
                key=lambda x: x[1]
            )
            return [key for key, _ in sorted_items[:count]]


class CacheManager:
    """多级缓存管理器 - 支持内存和磁盘缓存"""
    
    def __init__(self, 
                 memory_cache_size: int = 100,
                 disk_cache_dir: str = "cache",
                 disk_cache_size_mb: int = 500,
                 enable_prewarming: bool = True):
        """
        初始化缓存管理器
        
        Args:
            memory_cache_size: 内存缓存最大项数
            disk_cache_dir: 磁盘缓存目录
            disk_cache_size_mb: 磁盘缓存最大大小(MB)
            enable_prewarming: 是否启用缓存预热
        """
        # 内存缓存
        self._memory_cache = LRUCache(memory_cache_size)
        
        # 磁盘缓存配置
        self.disk_cache_dir = disk_cache_dir
        self.disk_cache_size_mb = disk_cache_size_mb
        self.enable_prewarming = enable_prewarming
        
        # 创建缓存目录
        os.makedirs(disk_cache_dir, exist_ok=True)
        
        # 缓存统计
        self._stats = CacheStats()
        self._stats_lock = threading.Lock()
        
        # 预热相关
        self._prewarming_callbacks: List[Callable[[], List[Tuple[str, Any]]]] = []
        self._prewarming_thread: Optional[threading.Thread] = None
        self._prewarming_active = False
        
        # 一致性检查
        self._consistency_check_interval = 300  # 5分钟
        self._consistency_thread: Optional[threading.Thread] = None
        self._consistency_active = False
        
        # 日志
        self.logger = LogManager.setup_logger('CacheManager', 'logs/cache.log')
        
        # 启动后台任务
        self._start_background_tasks()
    
    def get_frame_detection_cache(self, frame: np.ndarray) -> Optional[List]:
        """
        获取帧检测结果缓存
        
        Args:
            frame: 输入帧
            
        Returns:
            缓存的检测结果，如果不存在返回None
        """
        cache_key = self._generate_frame_key(frame)
        
        with self._stats_lock:
            self._stats.total_requests += 1
        
        # 先查内存缓存
        result = self._memory_cache.get(cache_key)
        if result is not None:
            with self._stats_lock:
                self._stats.memory_hits += 1
                self._update_hit_rate()
            return result
        
        # 再查磁盘缓存
        result = self._get_disk_cache(cache_key)
        if result is not None:
            # 将磁盘缓存结果加载到内存
            self._memory_cache.put(cache_key, result)
            with self._stats_lock:
                self._stats.disk_hits += 1
                self._update_hit_rate()
            return result
        
        # 缓存未命中
        with self._stats_lock:
            self._stats.misses += 1
            self._update_hit_rate()
        return None
    
    def put_frame_detection_cache(self, frame: np.ndarray, detection_results: List) -> None:
        """
        缓存帧检测结果
        
        Args:
            frame: 输入帧
            detection_results: 检测结果
        """
        cache_key = self._generate_frame_key(frame)
        
        # 存储到内存缓存
        self._memory_cache.put(cache_key, detection_results)
        
        # 异步存储到磁盘缓存
        threading.Thread(
            target=self._put_disk_cache,
            args=(cache_key, detection_results),
            daemon=True
        ).start()
    
    def get_cache_stats(self) -> CacheStats:
        """
        获取缓存统计信息
        
        Returns:
            缓存统计信息对象
        """
        with self._stats_lock:
            # 更新当前状态
            self._stats.memory_cache_size = self._memory_cache.size()
            self._stats.disk_cache_size_mb = self._get_disk_cache_size_mb()
            return CacheStats(
                memory_hits=self._stats.memory_hits,
                disk_hits=self._stats.disk_hits,
                misses=self._stats.misses,
                evictions=self._stats.evictions,
                total_requests=self._stats.total_requests,
                hit_rate=self._stats.hit_rate,
                memory_cache_size=self._stats.memory_cache_size,
                disk_cache_size_mb=self._stats.disk_cache_size_mb
            )
    
    def clear_cache(self) -> None:
        """清空所有缓存"""
        self._memory_cache.clear()
        self._clear_disk_cache()
        
        with self._stats_lock:
            self._stats = CacheStats()
        
        self.logger.info("所有缓存已清空")
    
    def prewarm_cache(self, data_provider: Callable[[], List[Tuple[str, Any]]]) -> None:
        """
        预热缓存
        
        Args:
            data_provider: 数据提供函数，返回(key, value)元组列表
        """
        if not self.enable_prewarming:
            return
        
        try:
            data_items = data_provider()
            prewarmed_count = 0
            
            for key, value in data_items:
                # 检查是否已存在
                if self._memory_cache.get(key) is None:
                    self._memory_cache.put(key, value)
                    prewarmed_count += 1
            
            self.logger.info(f"缓存预热完成，预热了 {prewarmed_count} 个项目")
            
        except Exception as e:
            self.logger.error(f"缓存预热失败: {str(e)}")
    
    def register_prewarming_callback(self, callback: Callable[[], List[Tuple[str, Any]]]) -> None:
        """
        注册预热回调函数
        
        Args:
            callback: 预热数据提供函数
        """
        self._prewarming_callbacks.append(callback)
    
    def invalidate_cache(self, pattern: Optional[str] = None) -> int:
        """
        使缓存失效
        
        Args:
            pattern: 键模式，如果为None则清空所有缓存
            
        Returns:
            失效的缓存项数量
        """
        invalidated_count = 0
        
        if pattern is None:
            # 清空所有缓存
            memory_size = self._memory_cache.size()
            self.clear_cache()
            return memory_size
        
        # 按模式失效
        keys_to_remove = []
        for key in self._memory_cache.keys():
            if pattern in key:
                keys_to_remove.append(key)
        
        for key in keys_to_remove:
            if self._memory_cache.remove(key):
                invalidated_count += 1
            # 同时删除磁盘缓存
            self._remove_disk_cache(key)
        
        self.logger.info(f"使 {invalidated_count} 个缓存项失效，模式: {pattern}")
        return invalidated_count
    
    def get_optimization_suggestions(self) -> List[str]:
        """
        获取缓存优化建议
        
        Returns:
            优化建议列表
        """
        suggestions = []
        stats = self.get_cache_stats()
        
        # 命中率建议
        if stats.hit_rate < 0.3:
            suggestions.append("缓存命中率较低，考虑增加内存缓存大小或优化缓存策略")
        elif stats.hit_rate > 0.8:
            suggestions.append("缓存命中率良好，当前配置较为合适")
        
        # 内存使用建议
        if stats.memory_cache_size > self._memory_cache.max_size * 0.9:
            suggestions.append("内存缓存接近满载，考虑增加缓存大小")
        
        # 磁盘使用建议
        if stats.disk_cache_size_mb > self.disk_cache_size_mb * 0.9:
            suggestions.append("磁盘缓存接近满载，考虑清理或增加磁盘缓存大小")
        
        # 性能建议
        if stats.disk_hits > stats.memory_hits:
            suggestions.append("磁盘缓存命中较多，考虑增加内存缓存大小以提升性能")
        
        return suggestions
    
    def _generate_frame_key(self, frame: np.ndarray) -> str:
        """
        生成帧的缓存键
        
        Args:
            frame: 输入帧
            
        Returns:
            缓存键字符串
        """
        # 使用帧内容的哈希作为键
        frame_bytes = frame.tobytes()
        return hashlib.md5(frame_bytes).hexdigest()
    
    def _get_disk_cache(self, key: str) -> Optional[Any]:
        """
        从磁盘缓存获取数据
        
        Args:
            key: 缓存键
            
        Returns:
            缓存值，如果不存在返回None
        """
        cache_file = os.path.join(self.disk_cache_dir, f"{key}.pkl")
        
        try:
            if os.path.exists(cache_file):
                with open(cache_file, 'rb') as f:
                    return pickle.load(f)
        except Exception as e:
            # 缓存文件损坏，删除它
            self.logger.warning(f"磁盘缓存文件损坏: {cache_file}, 错误: {str(e)}")
            try:
                os.remove(cache_file)
            except Exception:
                pass
        
        return None
    
    def _put_disk_cache(self, key: str, value: Any) -> None:
        """
        存储数据到磁盘缓存
        
        Args:
            key: 缓存键
            value: 缓存值
        """
        cache_file = os.path.join(self.disk_cache_dir, f"{key}.pkl")
        
        try:
            # 检查磁盘缓存大小限制
            if self._get_disk_cache_size_mb() > self.disk_cache_size_mb:
                self._cleanup_disk_cache()
            
            with open(cache_file, 'wb') as f:
                pickle.dump(value, f)
                
        except Exception as e:
            self.logger.warning(f"存储磁盘缓存失败: {str(e)}")
    
    def _remove_disk_cache(self, key: str) -> bool:
        """
        删除磁盘缓存文件
        
        Args:
            key: 缓存键
            
        Returns:
            True如果成功删除，False如果文件不存在或删除失败
        """
        cache_file = os.path.join(self.disk_cache_dir, f"{key}.pkl")
        
        try:
            if os.path.exists(cache_file):
                os.remove(cache_file)
                return True
        except Exception as e:
            self.logger.warning(f"删除磁盘缓存文件失败: {str(e)}")
        
        return False
    
    def _get_disk_cache_size_mb(self) -> float:
        """
        获取磁盘缓存大小（MB）
        
        Returns:
            磁盘缓存大小
        """
        total_size = 0
        try:
            for filename in os.listdir(self.disk_cache_dir):
                filepath = os.path.join(self.disk_cache_dir, filename)
                if os.path.isfile(filepath) and filename.endswith('.pkl'):
                    total_size += os.path.getsize(filepath)
        except Exception:
            pass
        
        return total_size / (1024 * 1024)
    
    def _cleanup_disk_cache(self) -> None:
        """清理磁盘缓存（删除最旧的文件）"""
        try:
            cache_files = []
            for filename in os.listdir(self.disk_cache_dir):
                filepath = os.path.join(self.disk_cache_dir, filename)
                if os.path.isfile(filepath) and filename.endswith('.pkl'):
                    mtime = os.path.getmtime(filepath)
                    cache_files.append((mtime, filepath))
            
            # 按修改时间排序，删除最旧的文件
            cache_files.sort()
            files_to_delete = len(cache_files) // 4  # 删除25%的文件
            
            for _, filepath in cache_files[:files_to_delete]:
                try:
                    os.remove(filepath)
                    with self._stats_lock:
                        self._stats.evictions += 1
                except Exception:
                    pass
                    
            self.logger.info(f"磁盘缓存清理完成，删除了 {files_to_delete} 个文件")
            
        except Exception as e:
            self.logger.error(f"磁盘缓存清理失败: {str(e)}")
    
    def _clear_disk_cache(self) -> None:
        """清空磁盘缓存"""
        try:
            for filename in os.listdir(self.disk_cache_dir):
                filepath = os.path.join(self.disk_cache_dir, filename)
                if os.path.isfile(filepath) and filename.endswith('.pkl'):
                    os.remove(filepath)
        except Exception as e:
            self.logger.error(f"清空磁盘缓存失败: {str(e)}")
    
    def _update_hit_rate(self) -> None:
        """更新命中率"""
        if self._stats.total_requests > 0:
            hits = self._stats.memory_hits + self._stats.disk_hits
            self._stats.hit_rate = hits / self._stats.total_requests
    
    def _start_background_tasks(self) -> None:
        """启动后台任务"""
        # 启动预热任务
        if self.enable_prewarming:
            self._prewarming_active = True
            self._prewarming_thread = threading.Thread(
                target=self._prewarming_loop,
                daemon=True
            )
            self._prewarming_thread.start()
        
        # 启动一致性检查任务
        self._consistency_active = True
        self._consistency_thread = threading.Thread(
            target=self._consistency_check_loop,
            daemon=True
        )
        self._consistency_thread.start()
    
    def _prewarming_loop(self) -> None:
        """预热循环"""
        while self._prewarming_active:
            try:
                time.sleep(60)  # 每分钟检查一次
                
                # 执行注册的预热回调
                for callback in self._prewarming_callbacks:
                    try:
                        self.prewarm_cache(callback)
                    except Exception as e:
                        self.logger.error(f"预热回调执行失败: {str(e)}")
                        
            except Exception as e:
                self.logger.error(f"预热循环出错: {str(e)}")
    
    def _consistency_check_loop(self) -> None:
        """一致性检查循环"""
        while self._consistency_active:
            try:
                time.sleep(self._consistency_check_interval)
                self._perform_consistency_check()
            except Exception as e:
                self.logger.error(f"一致性检查出错: {str(e)}")
    
    def _perform_consistency_check(self) -> None:
        """执行一致性检查"""
        try:
            # 检查内存缓存和磁盘缓存的一致性
            memory_keys = set(self._memory_cache.keys())
            disk_files = set()
            
            for filename in os.listdir(self.disk_cache_dir):
                if filename.endswith('.pkl'):
                    key = filename[:-4]  # 移除.pkl后缀
                    disk_files.add(key)
            
            # 检查不一致的项
            inconsistent_count = 0
            for key in memory_keys:
                if key not in disk_files:
                    # 内存中有但磁盘中没有，重新写入磁盘
                    value = self._memory_cache.get(key)
                    if value is not None:
                        self._put_disk_cache(key, value)
                        inconsistent_count += 1
            
            if inconsistent_count > 0:
                self.logger.info(f"一致性检查完成，修复了 {inconsistent_count} 个不一致项")
                
        except Exception as e:
            self.logger.error(f"一致性检查失败: {str(e)}")
    
    def shutdown(self) -> None:
        """关闭缓存管理器"""
        # 停止后台任务
        self._prewarming_active = False
        self._consistency_active = False
        
        # 等待线程结束
        if self._prewarming_thread:
            self._prewarming_thread.join(timeout=1.0)
        if self._consistency_thread:
            self._consistency_thread.join(timeout=1.0)
        
        self.logger.info("缓存管理器已关闭")