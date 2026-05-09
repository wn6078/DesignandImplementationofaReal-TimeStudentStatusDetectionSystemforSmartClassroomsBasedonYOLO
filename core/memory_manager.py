# -*- coding: utf-8 -*-
"""
内存管理器模块

提供QPixmap缓存管理、内存使用监控和自动垃圾回收机制。
需求 5.1: 确保QPixmap对象在适当时机显式释放内存
需求 5.2: 视频帧处理完成后立即清理相关的图像对象
需求 5.3: 切换视频文件时清理前一个视频的所有缓存数据
需求 5.4: 长时间运行时内存使用量保持在合理范围内
需求 5.5: 检测到内存使用异常时触发垃圾回收机制
"""

import gc
import time
import logging
import psutil
import threading
from typing import Dict, Optional, Any, List
from collections import OrderedDict
import numpy as np
from PyQt5.QtGui import QPixmap, QImage
from PyQt5.QtCore import QObject, pyqtSignal


class MemoryManager(QObject):
    """内存管理器
    
    管理QPixmap和其他图像对象的内存释放。
    实现需求 5.1: 确保QPixmap对象在适当时机显式释放内存
    实现需求 5.2: 视频帧处理完成后立即清理相关的图像对象
    实现需求 5.3: 切换视频文件时清理前一个视频的所有缓存数据
    实现需求 5.4: 长时间运行时内存使用量保持在合理范围内
    实现需求 5.5: 检测到内存使用异常时触发垃圾回收机制
    """
    
    # 信号定义
    memory_warning = pyqtSignal(float)  # 内存使用警告信号 (MB)
    cache_cleared = pyqtSignal(int)  # 缓存清理信号 (清理的项目数)
    gc_triggered = pyqtSignal(str)  # 垃圾回收触发信号 (原因)
    
    def __init__(self, max_cache_size: int = 50, memory_threshold_mb: float = 1000.0):
        """初始化内存管理器
        
        Args:
            max_cache_size: 最大缓存大小
            memory_threshold_mb: 内存使用阈值(MB)
        """
        super().__init__()
        
        # 缓存管理
        self.pixmap_cache: OrderedDict[str, QPixmap] = OrderedDict()
        self.max_cache_size = max_cache_size
        
        # 内存监控
        self.memory_threshold_mb = memory_threshold_mb
        self.last_memory_check = 0
        self.memory_check_interval = 5.0  # 5秒检查一次
        
        # 统计信息
        self.cache_hits = 0
        self.cache_misses = 0
        self.total_pixmaps_created = 0
        self.total_pixmaps_cleared = 0
        self.gc_trigger_count = 0
        
        # 线程安全
        self._lock = threading.RLock()
        
        # 日志
        self.logger = logging.getLogger(__name__)
        
        # 进程监控
        self.process = psutil.Process()
        
        self.logger.info(f"内存管理器初始化完成 - 最大缓存: {max_cache_size}, 内存阈值: {memory_threshold_mb}MB")
    
    def create_pixmap(self, image: np.ndarray, key: str) -> QPixmap:
        """创建QPixmap并加入缓存管理
        
        需求 5.1: 确保QPixmap对象在适当时机显式释放内存
        
        Args:
            image: numpy数组格式的图像 (BGR格式)
            key: 缓存键
            
        Returns:
            QPixmap: 创建的QPixmap对象
        """
        with self._lock:
            # 检查缓存
            if key in self.pixmap_cache:
                self.cache_hits += 1
                # 移动到末尾（LRU策略）
                self.pixmap_cache.move_to_end(key)
                return self.pixmap_cache[key]
            
            self.cache_misses += 1
            
            try:
                # 转换BGR到RGB
                rgb_image = image[:, :, ::-1].copy()
                
                # 获取图像尺寸
                h, w, ch = rgb_image.shape
                bytes_per_line = ch * w
                
                # 创建QImage
                q_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format_RGB888)
                
                # 创建QPixmap
                pixmap = QPixmap.fromImage(q_image)
                
                # 添加到缓存
                self._add_to_cache(key, pixmap)
                
                self.total_pixmaps_created += 1
                
                # 检查内存使用
                self._check_memory_usage()
                
                return pixmap
                
            except Exception as e:
                self.logger.error(f"创建QPixmap失败: {str(e)}")
                # 返回空的QPixmap
                return QPixmap()
    
    def create_pixmap_from_qimage(self, q_image: QImage, key: str) -> QPixmap:
        """从QImage创建QPixmap并加入缓存管理
        
        Args:
            q_image: QImage对象
            key: 缓存键
            
        Returns:
            QPixmap: 创建的QPixmap对象
        """
        with self._lock:
            # 检查缓存
            if key in self.pixmap_cache:
                self.cache_hits += 1
                self.pixmap_cache.move_to_end(key)
                return self.pixmap_cache[key]
            
            self.cache_misses += 1
            
            try:
                # 创建QPixmap
                pixmap = QPixmap.fromImage(q_image)
                
                # 添加到缓存
                self._add_to_cache(key, pixmap)
                
                self.total_pixmaps_created += 1
                
                # 检查内存使用
                self._check_memory_usage()
                
                return pixmap
                
            except Exception as e:
                self.logger.error(f"从QImage创建QPixmap失败: {str(e)}")
                return QPixmap()
    
    def _add_to_cache(self, key: str, pixmap: QPixmap) -> None:
        """添加QPixmap到缓存
        
        Args:
            key: 缓存键
            pixmap: QPixmap对象
        """
        # 检查缓存大小限制
        if len(self.pixmap_cache) >= self.max_cache_size:
            # 移除最旧的项目（LRU策略）
            oldest_key, oldest_pixmap = self.pixmap_cache.popitem(last=False)
            self._clear_pixmap(oldest_pixmap)
            self.total_pixmaps_cleared += 1
            self.logger.debug(f"缓存已满，移除最旧项目: {oldest_key}")
        
        # 添加新项目
        self.pixmap_cache[key] = pixmap
        self.logger.debug(f"添加QPixmap到缓存: {key}")
    
    def clear_pixmap(self, key: str) -> bool:
        """清理指定的QPixmap
        
        需求 5.2: 视频帧处理完成后立即清理相关的图像对象
        
        Args:
            key: 缓存键
            
        Returns:
            bool: 是否成功清理
        """
        with self._lock:
            if key in self.pixmap_cache:
                pixmap = self.pixmap_cache.pop(key)
                self._clear_pixmap(pixmap)
                self.total_pixmaps_cleared += 1
                self.logger.debug(f"清理QPixmap: {key}")
                return True
            return False
    
    def clear_all_pixmaps(self) -> int:
        """清理所有QPixmap
        
        需求 5.3: 切换视频文件时清理前一个视频的所有缓存数据
        
        Returns:
            int: 清理的QPixmap数量
        """
        with self._lock:
            cleared_count = len(self.pixmap_cache)
            
            # 清理所有QPixmap
            for pixmap in self.pixmap_cache.values():
                self._clear_pixmap(pixmap)
            
            self.pixmap_cache.clear()
            self.total_pixmaps_cleared += cleared_count
            
            # 触发垃圾回收
            self._trigger_garbage_collection("clear_all_pixmaps")
            
            # 发射信号
            self.cache_cleared.emit(cleared_count)
            
            self.logger.info(f"清理所有QPixmap缓存，共清理 {cleared_count} 个对象")
            return cleared_count
    
    def clear_pixmaps_by_prefix(self, prefix: str) -> int:
        """根据键前缀清理QPixmap
        
        Args:
            prefix: 键前缀
            
        Returns:
            int: 清理的QPixmap数量
        """
        with self._lock:
            keys_to_remove = [key for key in self.pixmap_cache.keys() if key.startswith(prefix)]
            cleared_count = 0
            
            for key in keys_to_remove:
                pixmap = self.pixmap_cache.pop(key)
                self._clear_pixmap(pixmap)
                cleared_count += 1
            
            self.total_pixmaps_cleared += cleared_count
            
            if cleared_count > 0:
                self.logger.info(f"根据前缀 '{prefix}' 清理了 {cleared_count} 个QPixmap")
            
            return cleared_count
    
    def _clear_pixmap(self, pixmap: QPixmap) -> None:
        """清理单个QPixmap对象
        
        Args:
            pixmap: 要清理的QPixmap对象
        """
        try:
            if pixmap and not pixmap.isNull():
                # 显式清理QPixmap
                pixmap = None
        except Exception as e:
            self.logger.warning(f"清理QPixmap时出错: {str(e)}")
    
    def get_memory_usage(self) -> Dict[str, Any]:
        """获取内存使用情况
        
        需求 5.4: 长时间运行时内存使用量保持在合理范围内
        
        Returns:
            Dict[str, Any]: 内存使用统计信息
        """
        try:
            # 获取进程内存信息
            memory_info = self.process.memory_info()
            memory_mb = memory_info.rss / 1024 / 1024
            
            # 获取系统内存信息
            system_memory = psutil.virtual_memory()
            
            with self._lock:
                usage_info = {
                    'process_memory_mb': round(memory_mb, 2),
                    'system_memory_percent': system_memory.percent,
                    'system_available_mb': round(system_memory.available / 1024 / 1024, 2),
                    'cache_size': len(self.pixmap_cache),
                    'max_cache_size': self.max_cache_size,
                    'memory_threshold_mb': self.memory_threshold_mb,
                    'cache_hit_rate': self._calculate_cache_hit_rate(),
                    'total_pixmaps_created': self.total_pixmaps_created,
                    'total_pixmaps_cleared': self.total_pixmaps_cleared,
                    'gc_trigger_count': self.gc_trigger_count
                }
            
            return usage_info
            
        except Exception as e:
            self.logger.error(f"获取内存使用情况失败: {str(e)}")
            return {}
    
    def _calculate_cache_hit_rate(self) -> float:
        """计算缓存命中率
        
        Returns:
            float: 缓存命中率 (0.0-1.0)
        """
        total_requests = self.cache_hits + self.cache_misses
        if total_requests == 0:
            return 0.0
        return self.cache_hits / total_requests
    
    def _check_memory_usage(self) -> None:
        """检查内存使用情况
        
        需求 5.5: 检测到内存使用异常时触发垃圾回收机制
        """
        current_time = time.time()
        
        # 限制检查频率
        if current_time - self.last_memory_check < self.memory_check_interval:
            return
        
        self.last_memory_check = current_time
        
        try:
            memory_info = self.process.memory_info()
            memory_mb = memory_info.rss / 1024 / 1024
            
            if memory_mb > self.memory_threshold_mb:
                self.logger.warning(f"内存使用超过阈值: {memory_mb:.1f}MB > {self.memory_threshold_mb}MB")
                
                # 发射内存警告信号
                self.memory_warning.emit(memory_mb)
                
                # 清理部分缓存
                self._cleanup_cache_on_memory_pressure()
                
                # 触发垃圾回收
                self._trigger_garbage_collection("memory_threshold_exceeded")
                
        except Exception as e:
            self.logger.error(f"检查内存使用情况时出错: {str(e)}")
    
    def _cleanup_cache_on_memory_pressure(self) -> None:
        """在内存压力下清理缓存"""
        with self._lock:
            # 清理一半的缓存（最旧的项目）
            cleanup_count = len(self.pixmap_cache) // 2
            
            if cleanup_count > 0:
                for _ in range(cleanup_count):
                    if self.pixmap_cache:
                        oldest_key, oldest_pixmap = self.pixmap_cache.popitem(last=False)
                        self._clear_pixmap(oldest_pixmap)
                        self.total_pixmaps_cleared += 1
                
                self.logger.info(f"内存压力下清理了 {cleanup_count} 个缓存项目")
    
    def _trigger_garbage_collection(self, reason: str) -> None:
        """触发垃圾回收
        
        Args:
            reason: 触发原因
        """
        try:
            collected = gc.collect()
            self.gc_trigger_count += 1
            
            self.logger.info(f"触发垃圾回收 (原因: {reason}), 回收对象数: {collected}")
            
            # 发射信号
            self.gc_triggered.emit(f"{reason}: {collected} objects collected")
            
        except Exception as e:
            self.logger.error(f"垃圾回收失败: {str(e)}")
    
    def force_cleanup(self) -> Dict[str, int]:
        """强制清理所有缓存和触发垃圾回收
        
        Returns:
            Dict[str, int]: 清理统计信息
        """
        with self._lock:
            # 清理所有缓存
            cleared_pixmaps = self.clear_all_pixmaps()
            
            # 触发垃圾回收
            collected_objects = gc.collect()
            self.gc_trigger_count += 1
            
            cleanup_stats = {
                'cleared_pixmaps': cleared_pixmaps,
                'collected_objects': collected_objects
            }
            
            self.logger.info(f"强制清理完成: {cleanup_stats}")
            return cleanup_stats
    
    def get_cache_info(self) -> Dict[str, Any]:
        """获取缓存信息
        
        Returns:
            Dict[str, Any]: 缓存统计信息
        """
        with self._lock:
            return {
                'cache_size': len(self.pixmap_cache),
                'max_cache_size': self.max_cache_size,
                'cache_keys': list(self.pixmap_cache.keys()),
                'cache_hits': self.cache_hits,
                'cache_misses': self.cache_misses,
                'hit_rate': self._calculate_cache_hit_rate(),
                'total_created': self.total_pixmaps_created,
                'total_cleared': self.total_pixmaps_cleared
            }
    
    def set_memory_threshold(self, threshold_mb: float) -> None:
        """设置内存阈值
        
        Args:
            threshold_mb: 新的内存阈值(MB)
        """
        self.memory_threshold_mb = threshold_mb
        self.logger.info(f"内存阈值已更新为: {threshold_mb}MB")
    
    def set_max_cache_size(self, max_size: int) -> None:
        """设置最大缓存大小
        
        Args:
            max_size: 新的最大缓存大小
        """
        with self._lock:
            old_size = self.max_cache_size
            self.max_cache_size = max_size
            
            # 如果新的大小更小，清理多余的缓存
            if max_size < len(self.pixmap_cache):
                excess_count = len(self.pixmap_cache) - max_size
                for _ in range(excess_count):
                    if self.pixmap_cache:
                        oldest_key, oldest_pixmap = self.pixmap_cache.popitem(last=False)
                        self._clear_pixmap(oldest_pixmap)
                        self.total_pixmaps_cleared += 1
                
                self.logger.info(f"缓存大小调整，清理了 {excess_count} 个多余项目")
            
            self.logger.info(f"最大缓存大小已从 {old_size} 更新为 {max_size}")

    def cleanup(self) -> None:
        """清理内存管理器资源
        
        释放所有缓存的pixmap并触发垃圾回收。
        """
        with self._lock:
            try:
                self.logger.info("开始清理内存管理器资源...")
                
                # 清理所有pixmap缓存
                cleared_count = self.clear_all_pixmaps()
                
                # 触发垃圾回收
                self._trigger_garbage_collection("cleanup")
                
                self.logger.info(f"内存管理器清理完成 - 清理了 {cleared_count} 个pixmap")
                
            except Exception as e:
                self.logger.error(f"清理内存管理器时出错: {e}", exc_info=True)
