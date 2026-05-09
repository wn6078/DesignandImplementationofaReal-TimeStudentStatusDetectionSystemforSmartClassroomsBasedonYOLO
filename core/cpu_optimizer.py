# -*- coding: utf-8 -*-
"""
CPU优化模块

提供CPU多核心推理优化、OpenMP支持和CPU内存管理。
需求 11.1: 支持OpenMP和多线程加速推理
需求 11.3: 提供CPU内存的智能管理和优化
需求 11.4: 支持多核心并行推理
需求 11.5: 实现CPU资源的动态分配和回收
"""

import os
import logging
import threading
import multiprocessing
import psutil
import time
from typing import Dict, Any, Optional, List, Callable, Tuple
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
import numpy as np

from utils.exception_handler import ExceptionHandler
from utils.exceptions import AnalysisSystemException
from core.resource_manager import ResourceManager


@dataclass
class CPUOptimizationConfig:
    """CPU优化配置"""
    enable_openmp: bool = True
    openmp_threads: Optional[int] = None  # None表示自动检测
    enable_multicore_inference: bool = True
    max_inference_threads: Optional[int] = None  # None表示自动检测
    enable_cpu_affinity: bool = True
    enable_memory_optimization: bool = True
    memory_pool_size_mb: int = 512
    enable_instruction_optimization: bool = True
    batch_size_per_core: int = 2
    enable_numa_optimization: bool = False


@dataclass
class CPUMetrics:
    """CPU性能指标"""
    timestamp: float = field(default_factory=time.time)
    cpu_usage_percent: float = 0.0
    cpu_frequency_mhz: float = 0.0
    cpu_temperature: Optional[float] = None
    memory_usage_mb: float = 0.0
    memory_available_mb: float = 0.0
    cache_hit_rate: float = 0.0
    inference_throughput: float = 0.0  # 推理吞吐量 (frames/second)
    average_inference_time: float = 0.0  # 平均推理时间 (ms)
    thread_utilization: Dict[int, float] = field(default_factory=dict)


class CPUMemoryPool:
    """CPU内存池管理器"""
    
    def __init__(self, pool_size_mb: int = 512):
        """初始化内存池
        
        Args:
            pool_size_mb: 内存池大小（MB）
        """
        self.pool_size_mb = pool_size_mb
        self.pool_size_bytes = pool_size_mb * 1024 * 1024
        self.logger = logging.getLogger(__name__)
        
        # 内存池
        self._memory_pool: List[np.ndarray] = []
        self._available_blocks: List[int] = []
        self._allocated_blocks: Dict[int, np.ndarray] = {}
        self._pool_lock = threading.RLock()
        
        # 统计信息
        self._allocations = 0
        self._deallocations = 0
        self._pool_hits = 0
        self._pool_misses = 0
        
        # 初始化内存池
        self._initialize_pool()
    
    def _initialize_pool(self) -> None:
        """初始化内存池"""
        try:
            # 创建多个不同大小的内存块
            block_sizes = [
                1024 * 1024,      # 1MB
                2 * 1024 * 1024,  # 2MB
                4 * 1024 * 1024,  # 4MB
                8 * 1024 * 1024,  # 8MB
            ]
            
            total_allocated = 0
            block_id = 0
            
            for block_size in block_sizes:
                blocks_per_size = max(1, (self.pool_size_bytes // len(block_sizes)) // block_size)
                
                for _ in range(blocks_per_size):
                    if total_allocated + block_size > self.pool_size_bytes:
                        break
                    
                    # 分配内存块
                    block = np.empty(block_size, dtype=np.uint8)
                    self._memory_pool.append(block)
                    self._available_blocks.append(block_id)
                    
                    total_allocated += block_size
                    block_id += 1
            
            self.logger.info(f"内存池初始化完成: {len(self._memory_pool)} 个块, "
                           f"总大小: {total_allocated / (1024*1024):.1f}MB")
            
        except Exception as e:
            self.logger.error(f"初始化内存池失败: {str(e)}")
    
    def allocate(self, size_bytes: int) -> Optional[np.ndarray]:
        """分配内存
        
        Args:
            size_bytes: 需要的内存大小（字节）
            
        Returns:
            分配的内存块，如果失败返回None
        """
        with self._pool_lock:
            self._allocations += 1
            
            # 查找合适的内存块
            for i, block_id in enumerate(self._available_blocks):
                block = self._memory_pool[block_id]
                if len(block) >= size_bytes:
                    # 找到合适的块
                    self._available_blocks.pop(i)
                    self._allocated_blocks[block_id] = block
                    self._pool_hits += 1
                    
                    # 返回所需大小的视图
                    return block[:size_bytes]
            
            # 内存池中没有合适的块
            self._pool_misses += 1
            self.logger.debug(f"内存池未命中，直接分配 {size_bytes} 字节")
            
            try:
                return np.empty(size_bytes, dtype=np.uint8)
            except MemoryError:
                self.logger.error(f"内存分配失败: {size_bytes} 字节")
                return None
    
    def deallocate(self, memory_block: np.ndarray) -> bool:
        """释放内存
        
        Args:
            memory_block: 要释放的内存块
            
        Returns:
            是否成功释放
        """
        with self._pool_lock:
            self._deallocations += 1
            
            # 查找对应的内存池块
            for block_id, allocated_block in self._allocated_blocks.items():
                if np.shares_memory(memory_block, allocated_block):
                    # 找到对应的块，释放回池中
                    del self._allocated_blocks[block_id]
                    self._available_blocks.append(block_id)
                    return True
            
            # 不是内存池分配的块，直接释放
            return True
    
    def get_stats(self) -> Dict[str, Any]:
        """获取内存池统计信息
        
        Returns:
            统计信息字典
        """
        with self._pool_lock:
            hit_rate = self._pool_hits / max(1, self._allocations)
            
            return {
                'pool_size_mb': self.pool_size_mb,
                'total_blocks': len(self._memory_pool),
                'available_blocks': len(self._available_blocks),
                'allocated_blocks': len(self._allocated_blocks),
                'allocations': self._allocations,
                'deallocations': self._deallocations,
                'pool_hits': self._pool_hits,
                'pool_misses': self._pool_misses,
                'hit_rate': hit_rate
            }


class CPUOptimizer:
    """CPU优化器
    
    提供CPU多核心推理优化、OpenMP支持和内存管理功能。
    """
    
    def __init__(self, 
                 config: Optional[CPUOptimizationConfig] = None,
                 resource_manager: Optional[ResourceManager] = None,
                 exception_handler: Optional[ExceptionHandler] = None):
        """初始化CPU优化器
        
        Args:
            config: CPU优化配置
            resource_manager: 资源管理器
            exception_handler: 异常处理器
        """
        self.config = config or CPUOptimizationConfig()
        self.resource_manager = resource_manager
        self.exception_handler = exception_handler
        self.logger = logging.getLogger(__name__)
        
        # CPU信息
        self.cpu_count = multiprocessing.cpu_count()
        self.logical_cpu_count = psutil.cpu_count(logical=True)
        
        # 内存池
        self.memory_pool: Optional[CPUMemoryPool] = None
        if self.config.enable_memory_optimization:
            self.memory_pool = CPUMemoryPool(self.config.memory_pool_size_mb)
        
        # 线程池
        self._inference_pool: Optional[ThreadPoolExecutor] = None
        self._process_pool: Optional[ProcessPoolExecutor] = None
        
        # 性能监控
        self._metrics_history: List[CPUMetrics] = []
        self._metrics_lock = threading.RLock()
        self._monitoring = False
        self._monitor_thread: Optional[threading.Thread] = None
        
        # OpenMP配置
        self._configure_openmp()
        
        # CPU亲和性配置
        if self.config.enable_cpu_affinity:
            self._configure_cpu_affinity()
        
        # 指令集优化
        if self.config.enable_instruction_optimization:
            self._configure_instruction_optimization()
        
        # 初始化线程池
        self._initialize_thread_pools()
        
        # 启动性能监控
        self.start_monitoring()
        
        self.logger.info(f"CPU优化器已初始化 - CPU核心数: {self.cpu_count}, "
                        f"逻辑CPU数: {self.logical_cpu_count}")
    
    def _configure_openmp(self) -> None:
        """配置OpenMP"""
        try:
            if not self.config.enable_openmp:
                return
            
            # 设置OpenMP线程数
            omp_threads = self.config.openmp_threads or self.cpu_count
            os.environ['OMP_NUM_THREADS'] = str(omp_threads)
            
            # 设置OpenMP调度策略
            os.environ['OMP_SCHEDULE'] = 'dynamic'
            
            # 设置OpenMP等待策略
            os.environ['OMP_WAIT_POLICY'] = 'active'
            
            # 设置OpenMP嵌套并行
            os.environ['OMP_NESTED'] = 'true'
            
            # 设置OpenMP最大活跃级别
            os.environ['OMP_MAX_ACTIVE_LEVELS'] = '2'
            
            self.logger.info(f"OpenMP已配置: {omp_threads} 线程")
            
        except Exception as e:
            self.logger.warning(f"配置OpenMP失败: {str(e)}")
    
    def _configure_cpu_affinity(self) -> None:
        """配置CPU亲和性"""
        try:
            if not self.config.enable_cpu_affinity:
                return
            
            # 获取当前进程
            current_process = psutil.Process()
            
            # 设置CPU亲和性到所有可用CPU
            available_cpus = list(range(self.logical_cpu_count))
            current_process.cpu_affinity(available_cpus)
            
            self.logger.info(f"CPU亲和性已设置: {available_cpus}")
            
        except Exception as e:
            self.logger.warning(f"配置CPU亲和性失败: {str(e)}")
    
    def _configure_instruction_optimization(self) -> None:
        """配置指令集优化"""
        try:
            if not self.config.enable_instruction_optimization:
                return
            
            # 设置NumPy优化
            try:
                import numpy as np
                # 启用多线程BLAS
                os.environ['OPENBLAS_NUM_THREADS'] = str(self.cpu_count)
                os.environ['MKL_NUM_THREADS'] = str(self.cpu_count)
                os.environ['NUMEXPR_NUM_THREADS'] = str(self.cpu_count)
                
                self.logger.info("NumPy/BLAS多线程优化已启用")
            except Exception as e:
                self.logger.warning(f"配置NumPy优化失败: {str(e)}")
            
            # 设置PyTorch优化
            try:
                import torch
                torch.set_num_threads(self.cpu_count)
                torch.set_num_interop_threads(self.cpu_count)
                
                # 启用CPU优化
                if hasattr(torch.backends, 'mkldnn'):
                    torch.backends.mkldnn.enabled = True
                
                self.logger.info("PyTorch CPU优化已启用")
            except Exception as e:
                self.logger.warning(f"配置PyTorch优化失败: {str(e)}")
            
        except Exception as e:
            self.logger.warning(f"配置指令集优化失败: {str(e)}")
    
    def _initialize_thread_pools(self) -> None:
        """初始化线程池"""
        try:
            # 推理线程池
            max_inference_threads = (self.config.max_inference_threads or 
                                   max(1, self.cpu_count // 2))
            
            self._inference_pool = ThreadPoolExecutor(
                max_workers=max_inference_threads,
                thread_name_prefix="CPUInference"
            )
            
            # 进程池（用于CPU密集型任务）
            if self.config.enable_multicore_inference:
                max_processes = max(1, self.cpu_count // 2)
                self._process_pool = ProcessPoolExecutor(
                    max_workers=max_processes
                )
            
            self.logger.info(f"线程池已初始化 - 推理线程: {max_inference_threads}, "
                           f"进程池: {max_processes if self._process_pool else 0}")
            
        except Exception as e:
            self.logger.error(f"初始化线程池失败: {str(e)}")
    
    def optimize_inference_batch(self, 
                                inference_func: Callable,
                                batch_data: List[Any],
                                **kwargs) -> List[Any]:
        """优化批量推理
        
        Args:
            inference_func: 推理函数
            batch_data: 批量数据
            **kwargs: 推理函数参数
            
        Returns:
            推理结果列表
        """
        if not batch_data:
            return []
        
        try:
            start_time = time.time()
            
            # 根据CPU核心数分割批次
            batch_size_per_core = self.config.batch_size_per_core
            num_cores = self.cpu_count if self.config.enable_multicore_inference else 1
            
            if len(batch_data) <= batch_size_per_core or num_cores == 1:
                # 单线程处理
                results = [inference_func(item, **kwargs) for item in batch_data]
            else:
                # 多线程并行处理
                results = self._parallel_inference(inference_func, batch_data, **kwargs)
            
            # 记录性能指标
            processing_time = time.time() - start_time
            throughput = len(batch_data) / processing_time
            
            self._update_performance_metrics(
                inference_time=processing_time * 1000,  # 转换为毫秒
                throughput=throughput,
                batch_size=len(batch_data)
            )
            
            return results
            
        except Exception as e:
            self.logger.error(f"批量推理优化失败: {str(e)}")
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "CPUOptimizer.optimize_inference_batch",
                    {'batch_size': len(batch_data)}
                )
            
            # 回退到单线程处理
            return [inference_func(item, **kwargs) for item in batch_data]
    
    def _parallel_inference(self, 
                          inference_func: Callable,
                          batch_data: List[Any],
                          **kwargs) -> List[Any]:
        """并行推理处理
        
        Args:
            inference_func: 推理函数
            batch_data: 批量数据
            **kwargs: 推理函数参数
            
        Returns:
            推理结果列表
        """
        # 分割数据到多个子批次
        batch_size_per_core = self.config.batch_size_per_core
        sub_batches = [
            batch_data[i:i + batch_size_per_core]
            for i in range(0, len(batch_data), batch_size_per_core)
        ]
        
        results = [None] * len(batch_data)
        
        # 使用线程池并行处理
        with self._inference_pool as executor:
            # 提交任务
            future_to_batch = {}
            for i, sub_batch in enumerate(sub_batches):
                future = executor.submit(
                    self._process_sub_batch,
                    inference_func,
                    sub_batch,
                    **kwargs
                )
                future_to_batch[future] = (i, len(sub_batch))
            
            # 收集结果
            for future in as_completed(future_to_batch):
                batch_idx, batch_size = future_to_batch[future]
                try:
                    sub_results = future.result()
                    
                    # 将结果放回正确位置
                    start_idx = batch_idx * batch_size_per_core
                    for j, result in enumerate(sub_results):
                        if start_idx + j < len(results):
                            results[start_idx + j] = result
                            
                except Exception as e:
                    self.logger.error(f"子批次处理失败: {str(e)}")
                    # 对失败的子批次使用单线程处理
                    start_idx = batch_idx * batch_size_per_core
                    sub_batch = sub_batches[batch_idx]
                    for j, item in enumerate(sub_batch):
                        try:
                            if start_idx + j < len(results):
                                results[start_idx + j] = inference_func(item, **kwargs)
                        except Exception as item_error:
                            self.logger.error(f"单项处理失败: {str(item_error)}")
                            results[start_idx + j] = None
        
        return results
    
    def _process_sub_batch(self, 
                          inference_func: Callable,
                          sub_batch: List[Any],
                          **kwargs) -> List[Any]:
        """处理子批次
        
        Args:
            inference_func: 推理函数
            sub_batch: 子批次数据
            **kwargs: 推理函数参数
            
        Returns:
            子批次结果列表
        """
        return [inference_func(item, **kwargs) for item in sub_batch]
    
    def allocate_memory(self, size_bytes: int) -> Optional[np.ndarray]:
        """分配优化的内存
        
        Args:
            size_bytes: 内存大小（字节）
            
        Returns:
            分配的内存块
        """
        if self.memory_pool:
            return self.memory_pool.allocate(size_bytes)
        else:
            try:
                return np.empty(size_bytes, dtype=np.uint8)
            except MemoryError:
                self.logger.error(f"内存分配失败: {size_bytes} 字节")
                return None
    
    def deallocate_memory(self, memory_block: np.ndarray) -> bool:
        """释放内存
        
        Args:
            memory_block: 内存块
            
        Returns:
            是否成功释放
        """
        if self.memory_pool:
            return self.memory_pool.deallocate(memory_block)
        else:
            # 对于非内存池分配的内存，Python会自动回收
            return True
    
    def optimize_cpu_usage(self) -> Dict[str, Any]:
        """优化CPU使用
        
        Returns:
            优化结果信息
        """
        try:
            optimization_results = {}
            
            # 获取当前CPU使用情况
            cpu_usage = psutil.cpu_percent(interval=1.0)
            memory_info = psutil.virtual_memory()
            
            # 动态调整线程数
            if cpu_usage > 80:
                # CPU使用率过高，减少线程数
                self._adjust_thread_pool_size(decrease=True)
                optimization_results['thread_adjustment'] = 'decreased'
            elif cpu_usage < 30:
                # CPU使用率较低，可以增加线程数
                self._adjust_thread_pool_size(decrease=False)
                optimization_results['thread_adjustment'] = 'increased'
            else:
                optimization_results['thread_adjustment'] = 'no_change'
            
            # 内存优化
            if memory_info.percent > 85:
                # 内存使用率过高，清理内存池
                if self.memory_pool:
                    stats_before = self.memory_pool.get_stats()
                    # 这里可以实现内存池清理逻辑
                    optimization_results['memory_cleanup'] = True
            
            # 更新配置
            optimization_results.update({
                'cpu_usage': cpu_usage,
                'memory_usage': memory_info.percent,
                'current_threads': self._inference_pool._max_workers if self._inference_pool else 0
            })
            
            return optimization_results
            
        except Exception as e:
            self.logger.error(f"CPU使用优化失败: {str(e)}")
            return {'error': str(e)}
    
    def _adjust_thread_pool_size(self, decrease: bool = False) -> None:
        """调整线程池大小
        
        Args:
            decrease: 是否减少线程数
        """
        try:
            if not self._inference_pool:
                return
            
            current_size = self._inference_pool._max_workers
            
            if decrease:
                new_size = max(1, current_size - 1)
            else:
                max_size = self.cpu_count
                new_size = min(max_size, current_size + 1)
            
            if new_size != current_size:
                # 创建新的线程池
                old_pool = self._inference_pool
                self._inference_pool = ThreadPoolExecutor(
                    max_workers=new_size,
                    thread_name_prefix="CPUInference"
                )
                
                # 关闭旧线程池
                old_pool.shutdown(wait=False)
                
                self.logger.info(f"线程池大小已调整: {current_size} -> {new_size}")
                
        except Exception as e:
            self.logger.error(f"调整线程池大小失败: {str(e)}")
    
    def start_monitoring(self) -> None:
        """启动性能监控"""
        if self._monitoring:
            return
        
        self._monitoring = True
        self._monitor_thread = threading.Thread(
            target=self._monitoring_loop,
            name="CPUOptimizer-Monitor",
            daemon=True
        )
        self._monitor_thread.start()
        
        self.logger.info("CPU性能监控已启动")
    
    def stop_monitoring(self) -> None:
        """停止性能监控"""
        if not self._monitoring:
            return
        
        self._monitoring = False
        
        if self._monitor_thread and self._monitor_thread.is_alive():
            self._monitor_thread.join(timeout=2.0)
        
        self.logger.info("CPU性能监控已停止")
    
    def _monitoring_loop(self) -> None:
        """监控循环"""
        while self._monitoring:
            try:
                # 收集CPU指标
                metrics = self._collect_cpu_metrics()
                
                # 保存指标
                with self._metrics_lock:
                    self._metrics_history.append(metrics)
                    # 限制历史记录大小
                    if len(self._metrics_history) > 1000:
                        self._metrics_history.pop(0)
                
                # 执行自动优化
                if metrics.cpu_usage_percent > 85 or metrics.memory_usage_mb > 1000:
                    self.optimize_cpu_usage()
                
                # 休眠
                time.sleep(10.0)  # 每10秒监控一次
                
            except Exception as e:
                self.logger.error(f"CPU监控循环出错: {str(e)}")
                time.sleep(10.0)
    
    def _collect_cpu_metrics(self) -> CPUMetrics:
        """收集CPU指标
        
        Returns:
            CPU性能指标
        """
        # 系统指标
        cpu_usage = psutil.cpu_percent()
        memory_info = psutil.virtual_memory()
        
        # CPU频率
        cpu_freq = psutil.cpu_freq()
        cpu_frequency = cpu_freq.current if cpu_freq else 0.0
        
        # CPU温度（如果可用）
        cpu_temperature = None
        try:
            temps = psutil.sensors_temperatures()
            if 'coretemp' in temps:
                cpu_temperature = temps['coretemp'][0].current
        except Exception:
            pass
        
        # 线程利用率
        thread_utilization = {}
        if self._inference_pool:
            # 这里可以添加更详细的线程利用率统计
            thread_utilization['inference_pool'] = 0.0
        
        # 缓存命中率
        cache_hit_rate = 0.0
        if self.memory_pool:
            stats = self.memory_pool.get_stats()
            cache_hit_rate = stats['hit_rate']
        
        # 推理性能指标（从历史数据计算）
        inference_throughput = 0.0
        average_inference_time = 0.0
        
        with self._metrics_lock:
            if len(self._metrics_history) >= 2:
                recent_metrics = self._metrics_history[-10:]  # 最近10个数据点
                if recent_metrics:
                    inference_throughput = sum(m.inference_throughput for m in recent_metrics) / len(recent_metrics)
                    average_inference_time = sum(m.average_inference_time for m in recent_metrics) / len(recent_metrics)
        
        return CPUMetrics(
            cpu_usage_percent=cpu_usage,
            cpu_frequency_mhz=cpu_frequency,
            cpu_temperature=cpu_temperature,
            memory_usage_mb=memory_info.used / (1024 * 1024),
            memory_available_mb=memory_info.available / (1024 * 1024),
            cache_hit_rate=cache_hit_rate,
            inference_throughput=inference_throughput,
            average_inference_time=average_inference_time,
            thread_utilization=thread_utilization
        )
    
    def _update_performance_metrics(self, 
                                  inference_time: float,
                                  throughput: float,
                                  batch_size: int) -> None:
        """更新性能指标
        
        Args:
            inference_time: 推理时间（毫秒）
            throughput: 吞吐量（frames/second）
            batch_size: 批次大小
        """
        with self._metrics_lock:
            if self._metrics_history:
                latest_metrics = self._metrics_history[-1]
                latest_metrics.inference_throughput = throughput
                latest_metrics.average_inference_time = inference_time
    
    def get_cpu_metrics(self) -> Optional[CPUMetrics]:
        """获取最新CPU指标
        
        Returns:
            最新CPU指标
        """
        with self._metrics_lock:
            return self._metrics_history[-1] if self._metrics_history else None
    
    def get_metrics_history(self, duration_minutes: int = 60) -> List[CPUMetrics]:
        """获取CPU指标历史
        
        Args:
            duration_minutes: 历史时长（分钟）
            
        Returns:
            CPU指标历史列表
        """
        cutoff_time = time.time() - (duration_minutes * 60)
        
        with self._metrics_lock:
            return [m for m in self._metrics_history if m.timestamp >= cutoff_time]
    
    def get_optimization_stats(self) -> Dict[str, Any]:
        """获取优化统计信息
        
        Returns:
            优化统计信息
        """
        stats = {
            'cpu_info': {
                'cpu_count': self.cpu_count,
                'logical_cpu_count': self.logical_cpu_count
            },
            'config': {
                'openmp_enabled': self.config.enable_openmp,
                'multicore_inference': self.config.enable_multicore_inference,
                'cpu_affinity': self.config.enable_cpu_affinity,
                'memory_optimization': self.config.enable_memory_optimization,
                'instruction_optimization': self.config.enable_instruction_optimization
            },
            'thread_pools': {
                'inference_threads': self._inference_pool._max_workers if self._inference_pool else 0,
                'process_pool_size': self._process_pool._max_workers if self._process_pool else 0
            }
        }
        
        # 添加内存池统计
        if self.memory_pool:
            stats['memory_pool'] = self.memory_pool.get_stats()
        
        # 添加最新性能指标
        latest_metrics = self.get_cpu_metrics()
        if latest_metrics:
            stats['latest_metrics'] = {
                'cpu_usage': latest_metrics.cpu_usage_percent,
                'memory_usage_mb': latest_metrics.memory_usage_mb,
                'inference_throughput': latest_metrics.inference_throughput,
                'average_inference_time': latest_metrics.average_inference_time,
                'cache_hit_rate': latest_metrics.cache_hit_rate
            }
        
        return stats
    
    def shutdown(self) -> None:
        """关闭CPU优化器"""
        try:
            self.logger.info("正在关闭CPU优化器...")
            
            # 停止监控
            self.stop_monitoring()
            
            # 关闭线程池
            if self._inference_pool:
                self._inference_pool.shutdown(wait=True)
                self._inference_pool = None
            
            if self._process_pool:
                self._process_pool.shutdown(wait=True)
                self._process_pool = None
            
            # 清理内存池
            if self.memory_pool:
                # 内存池会被Python垃圾回收器自动清理
                self.memory_pool = None
            
            # 清理指标历史
            with self._metrics_lock:
                self._metrics_history.clear()
            
            self.logger.info("CPU优化器已关闭")
            
        except Exception as e:
            self.logger.error(f"关闭CPU优化器时出错: {str(e)}")