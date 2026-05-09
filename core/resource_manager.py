# -*- coding: utf-8 -*-
"""
资源管理器模块

提供自适应线程池管理、任务负载均衡分配和资源监控优化。
需求 10.1: 根据CPU核心数自动调整线程池大小
需求 10.2: 实现任务的负载均衡分配
需求 10.5: 实现资源使用的监控和优化
"""

import logging
import threading
import time
import psutil
import multiprocessing
from typing import Dict, Any, Optional, List, Callable, Tuple
from concurrent.futures import ThreadPoolExecutor, Future, as_completed
from dataclasses import dataclass, field
from queue import Queue, PriorityQueue, Empty
from enum import Enum
import numpy as np

from utils.exception_handler import ExceptionHandler
from utils.exceptions import AnalysisSystemException
from core.thread_synchronization import ThreadSynchronizationManager, ThreadSafeDict


class TaskPriority(Enum):
    """任务优先级枚举"""
    LOW = 3
    NORMAL = 2
    HIGH = 1
    CRITICAL = 0


@dataclass
class Task:
    """任务数据结构"""
    id: str
    func: Callable
    args: tuple = field(default_factory=tuple)
    kwargs: dict = field(default_factory=dict)
    priority: TaskPriority = TaskPriority.NORMAL
    created_time: float = field(default_factory=time.time)
    timeout: Optional[float] = None
    callback: Optional[Callable] = None
    error_callback: Optional[Callable] = None
    
    def __lt__(self, other):
        """支持优先级队列排序"""
        return self.priority.value < other.priority.value


@dataclass
class WorkerStats:
    """工作线程统计信息"""
    thread_id: str
    tasks_completed: int = 0
    tasks_failed: int = 0
    total_execution_time: float = 0.0
    average_execution_time: float = 0.0
    current_load: float = 0.0
    last_task_time: float = 0.0
    is_busy: bool = False


@dataclass
class ResourceMetrics:
    """资源使用指标"""
    timestamp: float = field(default_factory=time.time)
    cpu_usage_percent: float = 0.0
    memory_usage_mb: float = 0.0
    thread_pool_size: int = 0
    active_threads: int = 0
    pending_tasks: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0
    average_task_time: float = 0.0
    throughput_tasks_per_second: float = 0.0


class ResourceManager:
    """资源管理器
    
    提供自适应线程池管理、任务负载均衡和资源监控功能。
    """
    
    def __init__(self, 
                 exception_handler: Optional[ExceptionHandler] = None,
                 sync_manager: Optional[ThreadSynchronizationManager] = None,
                 initial_pool_size: Optional[int] = None,
                 max_pool_size: Optional[int] = None,
                 min_pool_size: int = 2):
        """初始化资源管理器
        
        Args:
            exception_handler: 异常处理器
            sync_manager: 线程同步管理器
            initial_pool_size: 初始线程池大小
            max_pool_size: 最大线程池大小
            min_pool_size: 最小线程池大小
        """
        self.exception_handler = exception_handler
        self.sync_manager = sync_manager or ThreadSynchronizationManager(exception_handler)
        self.logger = logging.getLogger(__name__)
        
        # CPU信息
        self.cpu_count = multiprocessing.cpu_count()
        self.logical_cpu_count = psutil.cpu_count(logical=True)
        
        # 线程池配置
        self.min_pool_size = max(min_pool_size, 1)
        self.max_pool_size = max_pool_size or min(self.cpu_count * 2, 16)
        self.initial_pool_size = initial_pool_size or max(self.cpu_count, self.min_pool_size)
        
        # 确保配置合理
        self.initial_pool_size = max(self.min_pool_size, 
                                   min(self.initial_pool_size, self.max_pool_size))
        
        # 线程池
        self._thread_pool: Optional[ThreadPoolExecutor] = None
        self._pool_lock = threading.RLock()
        
        # 任务队列和管理
        self._task_queue = PriorityQueue()
        self._pending_tasks: Dict[str, Task] = {}
        self._running_tasks: Dict[str, Future] = {}
        self._task_lock = threading.RLock()
        
        # 工作线程统计
        self._worker_stats: Dict[str, WorkerStats] = {}
        self._stats_lock = threading.RLock()
        
        # 资源监控
        self._resource_metrics: List[ResourceMetrics] = []
        self._metrics_lock = threading.RLock()
        self._monitoring = False
        self._monitor_thread: Optional[threading.Thread] = None
        
        # 自适应调整
        self._last_adjustment_time = time.time()
        self._adjustment_interval = 30.0  # 30秒调整一次
        self._performance_history: List[float] = []
        self._max_history_size = 100
        
        # 负载均衡
        self._load_balancer_enabled = True
        self._load_threshold_high = 0.8  # 高负载阈值
        self._load_threshold_low = 0.3   # 低负载阈值
        
        # 初始化线程池
        self._initialize_thread_pool()
        
        # 启动资源监控
        self.start_monitoring()
        
        self.logger.info(f"资源管理器已初始化 - CPU核心数: {self.cpu_count}, "
                        f"初始线程池大小: {self.initial_pool_size}")
    
    def _initialize_thread_pool(self) -> None:
        """初始化线程池"""
        with self._pool_lock:
            if self._thread_pool:
                self._thread_pool.shutdown(wait=False)
            
            self._thread_pool = ThreadPoolExecutor(
                max_workers=self.initial_pool_size,
                thread_name_prefix="ResourceManager"
            )
            
            # 初始化工作线程统计
            with self._stats_lock:
                self._worker_stats.clear()
                for i in range(self.initial_pool_size):
                    thread_id = f"worker_{i}"
                    self._worker_stats[thread_id] = WorkerStats(thread_id=thread_id)
    
    def submit_task(self, 
                   task_id: str,
                   func: Callable,
                   *args,
                   priority: TaskPriority = TaskPriority.NORMAL,
                   timeout: Optional[float] = None,
                   callback: Optional[Callable] = None,
                   error_callback: Optional[Callable] = None,
                   **kwargs) -> str:
        """提交任务到线程池
        
        Args:
            task_id: 任务ID
            func: 要执行的函数
            *args: 函数参数
            priority: 任务优先级
            timeout: 超时时间（秒）
            callback: 成功回调函数
            error_callback: 错误回调函数
            **kwargs: 函数关键字参数
            
        Returns:
            str: 任务ID
        """
        try:
            # 创建任务对象
            task = Task(
                id=task_id,
                func=func,
                args=args,
                kwargs=kwargs,
                priority=priority,
                timeout=timeout,
                callback=callback,
                error_callback=error_callback
            )
            
            # 添加到待处理任务
            with self._task_lock:
                self._pending_tasks[task_id] = task
                self._task_queue.put(task)
            
            # 执行任务
            self._execute_next_task()
            
            self.logger.debug(f"任务已提交: {task_id}, 优先级: {priority.name}")
            return task_id
            
        except Exception as e:
            error_msg = f"提交任务失败: {str(e)}"
            self.logger.error(error_msg)
            
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ResourceManager.submit_task",
                    {'task_id': task_id, 'func': str(func)}
                )
            
            raise AnalysisSystemException(error_msg) from e
    
    def _execute_next_task(self) -> None:
        """执行下一个任务"""
        try:
            # 获取最高优先级任务
            task = None
            with self._task_lock:
                if not self._task_queue.empty():
                    task = self._task_queue.get_nowait()
            
            if not task:
                return
            
            # 选择最佳工作线程
            worker_id = self._select_best_worker()
            
            # 提交到线程池执行
            with self._pool_lock:
                if self._thread_pool:
                    future = self._thread_pool.submit(
                        self._execute_task_wrapper, task, worker_id
                    )
                    
                    with self._task_lock:
                        self._running_tasks[task.id] = future
                        # 从待处理任务中移除
                        self._pending_tasks.pop(task.id, None)
                    
                    # 更新工作线程状态
                    with self._stats_lock:
                        if worker_id in self._worker_stats:
                            self._worker_stats[worker_id].is_busy = True
                            self._worker_stats[worker_id].last_task_time = time.time()
        
        except Empty:
            # 队列为空，正常情况
            pass
        except Exception as e:
            self.logger.error(f"执行任务时出错: {str(e)}")
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ResourceManager._execute_next_task"
                )
    
    def _execute_task_wrapper(self, task: Task, worker_id: str) -> Any:
        """任务执行包装器
        
        Args:
            task: 任务对象
            worker_id: 工作线程ID
            
        Returns:
            Any: 任务执行结果
        """
        start_time = time.time()
        result = None
        error = None
        
        try:
            # 执行任务
            if task.timeout:
                # TODO: 实现超时控制
                result = task.func(*task.args, **task.kwargs)
            else:
                result = task.func(*task.args, **task.kwargs)
            
            # 调用成功回调
            if task.callback:
                try:
                    task.callback(result)
                except Exception as cb_error:
                    self.logger.warning(f"任务回调执行失败: {str(cb_error)}")
            
        except Exception as e:
            error = e
            self.logger.error(f"任务执行失败 [{task.id}]: {str(e)}")
            
            # 调用错误回调
            if task.error_callback:
                try:
                    task.error_callback(e)
                except Exception as cb_error:
                    self.logger.warning(f"错误回调执行失败: {str(cb_error)}")
            
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, f"ResourceManager.task_execution.{task.id}",
                    {'task_id': task.id, 'worker_id': worker_id}
                )
        
        finally:
            # 更新统计信息
            execution_time = time.time() - start_time
            self._update_worker_stats(worker_id, execution_time, error is None)
            
            # 清理运行中的任务
            with self._task_lock:
                self._running_tasks.pop(task.id, None)
            
            # 尝试执行下一个任务
            self._execute_next_task()
        
        if error:
            raise error
        
        return result
    
    def _select_best_worker(self) -> str:
        """选择最佳工作线程
        
        Returns:
            str: 工作线程ID
        """
        if not self._load_balancer_enabled:
            # 简单轮询选择
            with self._stats_lock:
                worker_ids = list(self._worker_stats.keys())
                if worker_ids:
                    return min(worker_ids, key=lambda w: self._worker_stats[w].tasks_completed)
        
        # 负载均衡选择
        with self._stats_lock:
            best_worker = None
            min_load = float('inf')
            
            for worker_id, stats in self._worker_stats.items():
                # 计算工作线程负载
                load_score = self._calculate_worker_load(stats)
                
                if load_score < min_load:
                    min_load = load_score
                    best_worker = worker_id
            
            return best_worker or "worker_0"
    
    def _calculate_worker_load(self, stats: WorkerStats) -> float:
        """计算工作线程负载分数
        
        Args:
            stats: 工作线程统计信息
            
        Returns:
            float: 负载分数（越低越好）
        """
        # 基础负载：当前是否忙碌
        base_load = 1.0 if stats.is_busy else 0.0
        
        # 历史负载：平均执行时间
        time_load = stats.average_execution_time / 10.0  # 归一化到0-1范围
        
        # 任务数量负载
        task_load = stats.tasks_completed / 1000.0  # 归一化
        
        # 最近活跃度
        current_time = time.time()
        time_since_last_task = current_time - stats.last_task_time
        recency_load = max(0, 1.0 - time_since_last_task / 60.0)  # 1分钟内的活跃度
        
        # 综合负载分数
        total_load = (base_load * 0.4 + 
                     time_load * 0.3 + 
                     task_load * 0.2 + 
                     recency_load * 0.1)
        
        return total_load
    
    def _update_worker_stats(self, worker_id: str, execution_time: float, success: bool) -> None:
        """更新工作线程统计信息
        
        Args:
            worker_id: 工作线程ID
            execution_time: 执行时间
            success: 是否成功
        """
        with self._stats_lock:
            if worker_id not in self._worker_stats:
                self._worker_stats[worker_id] = WorkerStats(thread_id=worker_id)
            
            stats = self._worker_stats[worker_id]
            
            # 更新统计
            if success:
                stats.tasks_completed += 1
            else:
                stats.tasks_failed += 1
            
            stats.total_execution_time += execution_time
            total_tasks = stats.tasks_completed + stats.tasks_failed
            
            if total_tasks > 0:
                stats.average_execution_time = stats.total_execution_time / total_tasks
            
            stats.is_busy = False
            stats.last_task_time = time.time()
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态
        
        Args:
            task_id: 任务ID
            
        Returns:
            Optional[Dict[str, Any]]: 任务状态信息
        """
        with self._task_lock:
            # 检查待处理任务
            if task_id in self._pending_tasks:
                task = self._pending_tasks[task_id]
                return {
                    'status': 'pending',
                    'priority': task.priority.name,
                    'created_time': task.created_time,
                    'wait_time': time.time() - task.created_time
                }
            
            # 检查运行中任务
            if task_id in self._running_tasks:
                future = self._running_tasks[task_id]
                return {
                    'status': 'running',
                    'done': future.done(),
                    'cancelled': future.cancelled()
                }
        
        return None
    
    def cancel_task(self, task_id: str) -> bool:
        """取消任务
        
        Args:
            task_id: 任务ID
            
        Returns:
            bool: 是否成功取消
        """
        with self._task_lock:
            # 取消待处理任务
            if task_id in self._pending_tasks:
                del self._pending_tasks[task_id]
                # 从队列中移除比较复杂，这里简化处理
                self.logger.info(f"已取消待处理任务: {task_id}")
                return True
            
            # 取消运行中任务
            if task_id in self._running_tasks:
                future = self._running_tasks[task_id]
                cancelled = future.cancel()
                if cancelled:
                    del self._running_tasks[task_id]
                    self.logger.info(f"已取消运行中任务: {task_id}")
                return cancelled
        
        return False
    
    def adjust_thread_pool_size(self, target_size: Optional[int] = None) -> bool:
        """调整线程池大小
        
        Args:
            target_size: 目标大小，None表示自动调整
            
        Returns:
            bool: 是否成功调整
        """
        try:
            if target_size is None:
                target_size = self._calculate_optimal_pool_size()
            
            # 限制在合理范围内
            target_size = max(self.min_pool_size, min(target_size, self.max_pool_size))
            
            with self._pool_lock:
                current_size = self._thread_pool._max_workers if self._thread_pool else 0
                
                if target_size == current_size:
                    return True
                
                self.logger.info(f"调整线程池大小: {current_size} -> {target_size}")
                
                # 创建新的线程池
                old_pool = self._thread_pool
                self._thread_pool = ThreadPoolExecutor(
                    max_workers=target_size,
                    thread_name_prefix="ResourceManager"
                )
                
                # 更新工作线程统计
                with self._stats_lock:
                    # 保留现有统计，添加新的工作线程
                    for i in range(len(self._worker_stats), target_size):
                        thread_id = f"worker_{i}"
                        self._worker_stats[thread_id] = WorkerStats(thread_id=thread_id)
                    
                    # 移除多余的工作线程统计
                    if target_size < len(self._worker_stats):
                        worker_ids = list(self._worker_stats.keys())
                        for worker_id in worker_ids[target_size:]:
                            del self._worker_stats[worker_id]
                
                # 关闭旧线程池
                if old_pool:
                    threading.Thread(
                        target=lambda: old_pool.shutdown(wait=True),
                        daemon=True
                    ).start()
                
                return True
                
        except Exception as e:
            self.logger.error(f"调整线程池大小失败: {str(e)}")
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ResourceManager.adjust_thread_pool_size",
                    {'target_size': target_size}
                )
            return False
    
    def _calculate_optimal_pool_size(self) -> int:
        """计算最优线程池大小
        
        Returns:
            int: 最优线程池大小
        """
        # 获取系统资源使用情况
        cpu_usage = psutil.cpu_percent(interval=0.1)
        memory_info = psutil.virtual_memory()
        
        # 获取当前性能指标
        current_metrics = self.get_resource_metrics()
        
        # 基于CPU使用率调整
        if cpu_usage > 80:
            # CPU使用率过高，减少线程数
            adjustment = -1
        elif cpu_usage < 30:
            # CPU使用率较低，可以增加线程数
            adjustment = 1
        else:
            adjustment = 0
        
        # 基于内存使用率调整
        if memory_info.percent > 85:
            adjustment -= 1
        
        # 基于任务队列长度调整
        pending_tasks = len(self._pending_tasks)
        if pending_tasks > 10:
            adjustment += 1
        elif pending_tasks == 0:
            adjustment -= 1
        
        # 基于平均任务执行时间调整
        if current_metrics and current_metrics.average_task_time > 5.0:
            # 任务执行时间较长，增加线程数
            adjustment += 1
        
        # 计算新的线程池大小
        with self._pool_lock:
            current_size = self._thread_pool._max_workers if self._thread_pool else self.initial_pool_size
        
        new_size = current_size + adjustment
        
        # 确保在合理范围内
        return max(self.min_pool_size, min(new_size, self.max_pool_size))
    
    def start_monitoring(self) -> None:
        """启动资源监控"""
        if self._monitoring:
            return
        
        self._monitoring = True
        self._monitor_thread = threading.Thread(
            target=self._monitoring_loop,
            name="ResourceMonitor",
            daemon=True
        )
        self._monitor_thread.start()
        
        self.logger.info("资源监控已启动")
    
    def stop_monitoring(self) -> None:
        """停止资源监控"""
        if not self._monitoring:
            return
        
        self._monitoring = False
        
        if self._monitor_thread and self._monitor_thread.is_alive():
            self._monitor_thread.join(timeout=2.0)
        
        self.logger.info("资源监控已停止")
    
    def _monitoring_loop(self) -> None:
        """监控循环"""
        while self._monitoring:
            try:
                # 收集资源指标
                metrics = self._collect_resource_metrics()
                
                # 保存指标
                with self._metrics_lock:
                    self._resource_metrics.append(metrics)
                    # 限制历史记录大小
                    if len(self._resource_metrics) > self._max_history_size:
                        self._resource_metrics.pop(0)
                
                # 检查是否需要自适应调整
                current_time = time.time()
                if current_time - self._last_adjustment_time > self._adjustment_interval:
                    self._perform_adaptive_adjustment(metrics)
                    self._last_adjustment_time = current_time
                
                # 休眠
                time.sleep(5.0)  # 每5秒收集一次指标
                
            except Exception as e:
                self.logger.error(f"资源监控循环出错: {str(e)}")
                time.sleep(5.0)
    
    def _collect_resource_metrics(self) -> ResourceMetrics:
        """收集资源指标
        
        Returns:
            ResourceMetrics: 资源指标
        """
        # 系统资源
        cpu_usage = psutil.cpu_percent()
        memory_info = psutil.virtual_memory()
        
        # 线程池状态
        with self._pool_lock:
            thread_pool_size = self._thread_pool._max_workers if self._thread_pool else 0
        
        # 任务统计
        with self._task_lock:
            pending_tasks = len(self._pending_tasks)
            running_tasks = len(self._running_tasks)
        
        # 工作线程统计
        with self._stats_lock:
            total_completed = sum(stats.tasks_completed for stats in self._worker_stats.values())
            total_failed = sum(stats.tasks_failed for stats in self._worker_stats.values())
            
            # 计算平均任务时间
            total_time = sum(stats.total_execution_time for stats in self._worker_stats.values())
            total_tasks = total_completed + total_failed
            avg_task_time = total_time / total_tasks if total_tasks > 0 else 0.0
            
            # 计算吞吐量
            active_threads = sum(1 for stats in self._worker_stats.values() if stats.is_busy)
        
        # 计算吞吐量（基于最近的指标）
        throughput = 0.0
        with self._metrics_lock:
            if len(self._resource_metrics) >= 2:
                recent_metrics = self._resource_metrics[-2:]
                time_diff = recent_metrics[1].timestamp - recent_metrics[0].timestamp
                task_diff = recent_metrics[1].completed_tasks - recent_metrics[0].completed_tasks
                
                if time_diff > 0:
                    throughput = task_diff / time_diff
        
        return ResourceMetrics(
            cpu_usage_percent=cpu_usage,
            memory_usage_mb=memory_info.used / (1024 * 1024),
            thread_pool_size=thread_pool_size,
            active_threads=active_threads,
            pending_tasks=pending_tasks,
            completed_tasks=total_completed,
            failed_tasks=total_failed,
            average_task_time=avg_task_time,
            throughput_tasks_per_second=throughput
        )
    
    def _perform_adaptive_adjustment(self, current_metrics: ResourceMetrics) -> None:
        """执行自适应调整
        
        Args:
            current_metrics: 当前资源指标
        """
        try:
            # 记录性能历史
            self._performance_history.append(current_metrics.throughput_tasks_per_second)
            if len(self._performance_history) > 10:
                self._performance_history.pop(0)
            
            # 分析性能趋势
            should_adjust = False
            
            # CPU使用率检查
            if current_metrics.cpu_usage_percent > 85:
                self.logger.warning(f"CPU使用率过高: {current_metrics.cpu_usage_percent:.1f}%")
                should_adjust = True
            
            # 内存使用检查
            if current_metrics.memory_usage_mb > 1000:  # 1GB
                self.logger.warning(f"内存使用过高: {current_metrics.memory_usage_mb:.1f}MB")
                should_adjust = True
            
            # 任务队列积压检查
            if current_metrics.pending_tasks > 20:
                self.logger.warning(f"任务队列积压: {current_metrics.pending_tasks} 个任务")
                should_adjust = True
            
            # 执行调整
            if should_adjust:
                self.adjust_thread_pool_size()
                
        except Exception as e:
            self.logger.error(f"自适应调整失败: {str(e)}")
    
    def get_resource_metrics(self) -> Optional[ResourceMetrics]:
        """获取最新的资源指标
        
        Returns:
            Optional[ResourceMetrics]: 最新资源指标
        """
        with self._metrics_lock:
            return self._resource_metrics[-1] if self._resource_metrics else None
    
    def get_resource_history(self, duration_minutes: int = 60) -> List[ResourceMetrics]:
        """获取资源历史数据
        
        Args:
            duration_minutes: 历史数据时长（分钟）
            
        Returns:
            List[ResourceMetrics]: 历史资源指标列表
        """
        cutoff_time = time.time() - (duration_minutes * 60)
        
        with self._metrics_lock:
            return [m for m in self._resource_metrics if m.timestamp >= cutoff_time]
    
    def get_worker_statistics(self) -> Dict[str, WorkerStats]:
        """获取工作线程统计信息
        
        Returns:
            Dict[str, WorkerStats]: 工作线程统计字典
        """
        with self._stats_lock:
            return {k: WorkerStats(
                thread_id=v.thread_id,
                tasks_completed=v.tasks_completed,
                tasks_failed=v.tasks_failed,
                total_execution_time=v.total_execution_time,
                average_execution_time=v.average_execution_time,
                current_load=self._calculate_worker_load(v),
                last_task_time=v.last_task_time,
                is_busy=v.is_busy
            ) for k, v in self._worker_stats.items()}
    
    def get_system_info(self) -> Dict[str, Any]:
        """获取系统信息
        
        Returns:
            Dict[str, Any]: 系统信息
        """
        return {
            'cpu_count': self.cpu_count,
            'logical_cpu_count': self.logical_cpu_count,
            'thread_pool_config': {
                'min_size': self.min_pool_size,
                'max_size': self.max_pool_size,
                'current_size': self._thread_pool._max_workers if self._thread_pool else 0
            },
            'load_balancer_enabled': self._load_balancer_enabled,
            'monitoring_active': self._monitoring
        }
    
    def shutdown(self, wait: bool = True) -> None:
        """关闭资源管理器
        
        Args:
            wait: 是否等待所有任务完成
        """
        try:
            self.logger.info("正在关闭资源管理器...")
            
            # 停止监控
            self.stop_monitoring()
            
            # 关闭线程池
            with self._pool_lock:
                if self._thread_pool:
                    self._thread_pool.shutdown(wait=wait)
                    self._thread_pool = None
            
            # 清理任务队列
            with self._task_lock:
                self._pending_tasks.clear()
                self._running_tasks.clear()
                
                # 清空队列
                while not self._task_queue.empty():
                    try:
                        self._task_queue.get_nowait()
                    except Empty:
                        break
            
            # 清理统计信息
            with self._stats_lock:
                self._worker_stats.clear()
            
            with self._metrics_lock:
                self._resource_metrics.clear()
            
            self.logger.info("资源管理器已关闭")
            
        except Exception as e:
            self.logger.error(f"关闭资源管理器时出错: {str(e)}")
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ResourceManager.shutdown"
                )