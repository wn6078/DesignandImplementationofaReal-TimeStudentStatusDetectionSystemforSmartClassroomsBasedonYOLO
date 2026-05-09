# -*- coding: utf-8 -*-
"""
自适应性能优化模块

实现硬件配置自动检测、实时负载监控和资源调整、性能基准测试功能。
需求 12.1: 自动检测硬件配置并调整性能参数
需求 12.2: 根据实时负载动态调整资源分配
需求 12.3: 提供性能基准测试和自动调优功能
需求 12.4: 支持用户自定义性能优化策略
需求 12.5: 实现性能退化检测和自动恢复机制
"""

import logging
import threading
import time
import psutil
import platform
import subprocess
import json
import os
from typing import Dict, Any, Optional, List, Callable, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
import numpy as np

from utils.exception_handler import ExceptionHandler
from utils.exceptions import AnalysisSystemException

# Conditional imports to handle import issues
try:
    from core.performance_monitor import PerformanceMonitor, PerformanceMetrics
except ImportError:
    # Create mock classes for testing
    from dataclasses import dataclass
    
    @dataclass
    class PerformanceMetrics:
        timestamp: float
        fps: float
        cpu_usage: float
        memory_usage_mb: float
        inference_time_ms: float
        queue_size: int
        batch_size: int
        throughput_fps: float = 0.0
        detection_latency_ms: float = 0.0
        tracking_latency_ms: float = 0.0
        database_latency_ms: float = 0.0
        cache_hit_rate: float = 0.0
        active_threads: int = 0
        disk_usage_mb: float = 0.0
    
    class PerformanceMonitor:
        def __init__(self):
            pass
        
        def get_current_metrics(self):
            return PerformanceMetrics(0, 0, 0, 0, 0, 0, 0)
        
        def get_metrics_history(self, duration):
            return []

try:
    from core.resource_manager import ResourceManager
except ImportError:
    ResourceManager = None

try:
    from core.cpu_optimizer import CPUOptimizer
except ImportError:
    CPUOptimizer = None


class HardwareType(Enum):
    """硬件类型枚举"""
    DESKTOP = "desktop"
    LAPTOP = "laptop"
    SERVER = "server"
    EMBEDDED = "embedded"
    UNKNOWN = "unknown"


class OptimizationStrategy(Enum):
    """优化策略枚举"""
    PERFORMANCE = "performance"  # 性能优先
    BALANCED = "balanced"       # 平衡模式
    POWER_SAVE = "power_save"   # 节能模式
    CUSTOM = "custom"           # 自定义策略


@dataclass
class HardwareProfile:
    """硬件配置信息"""
    cpu_model: str
    cpu_cores: int
    cpu_threads: int
    cpu_base_frequency: float  # GHz
    cpu_max_frequency: float   # GHz
    memory_total_gb: float
    memory_available_gb: float
    disk_type: str  # SSD/HDD
    disk_total_gb: float
    disk_available_gb: float
    gpu_available: bool
    gpu_model: Optional[str] = None
    gpu_memory_gb: Optional[float] = None
    hardware_type: HardwareType = HardwareType.UNKNOWN
    thermal_design_power: Optional[int] = None  # TDP in watts
    
    def get_performance_score(self) -> float:
        """计算硬件性能分数"""
        # 基础CPU分数
        cpu_score = (self.cpu_cores * self.cpu_max_frequency * 10)
        
        # 内存分数
        memory_score = self.memory_total_gb * 5
        
        # 存储分数
        storage_score = 20 if self.disk_type == "SSD" else 10
        
        # GPU分数
        gpu_score = 50 if self.gpu_available else 0
        
        return cpu_score + memory_score + storage_score + gpu_score


@dataclass
class OptimizationConfig:
    """优化配置"""
    strategy: OptimizationStrategy = OptimizationStrategy.BALANCED
    target_fps: float = 30.0
    max_cpu_usage: float = 80.0
    max_memory_usage: float = 85.0
    enable_auto_adjustment: bool = True
    adjustment_interval: float = 30.0  # seconds
    performance_threshold: float = 0.8  # 性能阈值
    degradation_threshold: float = 0.6  # 性能退化阈值
    recovery_attempts: int = 3
    
    # 用户自定义参数
    custom_batch_size: Optional[int] = None
    custom_thread_count: Optional[int] = None
    custom_memory_limit: Optional[float] = None


@dataclass
class BenchmarkResult:
    """基准测试结果"""
    test_name: str
    duration_seconds: float
    fps: float
    cpu_usage: float
    memory_usage_mb: float
    inference_time_ms: float
    throughput: float
    score: float  # 综合评分
    timestamp: float = field(default_factory=time.time)


@dataclass
class PerformanceBaseline:
    """性能基线"""
    baseline_fps: float
    baseline_cpu_usage: float
    baseline_memory_usage: float
    baseline_inference_time: float
    established_time: float = field(default_factory=time.time)
    sample_count: int = 0


class OptimizationStrategy_Interface(ABC):
    """优化策略接口"""
    
    @abstractmethod
    def get_optimal_config(self, 
                          hardware_profile: HardwareProfile,
                          current_metrics: PerformanceMetrics) -> Dict[str, Any]:
        """获取最优配置"""
        pass
    
    @abstractmethod
    def should_adjust(self, 
                     current_metrics: PerformanceMetrics,
                     baseline: PerformanceBaseline) -> bool:
        """判断是否需要调整"""
        pass


class PerformanceStrategy(OptimizationStrategy_Interface):
    """性能优先策略"""
    
    def get_optimal_config(self, 
                          hardware_profile: HardwareProfile,
                          current_metrics: PerformanceMetrics) -> Dict[str, Any]:
        """获取性能优先配置"""
        return {
            'batch_size': min(8, hardware_profile.cpu_cores * 2),
            'thread_count': hardware_profile.cpu_threads,
            'memory_limit_mb': hardware_profile.memory_total_gb * 1024 * 0.8,
            'enable_multicore': True,
            'enable_cache': True,
            'cache_size_mb': min(1024, hardware_profile.memory_total_gb * 100)
        }
    
    def should_adjust(self, 
                     current_metrics: PerformanceMetrics,
                     baseline: PerformanceBaseline) -> bool:
        """性能优先策略的调整判断"""
        # 如果FPS低于基线的80%，需要调整
        return current_metrics.fps < baseline.baseline_fps * 0.8


class BalancedStrategy(OptimizationStrategy_Interface):
    """平衡策略"""
    
    def get_optimal_config(self, 
                          hardware_profile: HardwareProfile,
                          current_metrics: PerformanceMetrics) -> Dict[str, Any]:
        """获取平衡配置"""
        return {
            'batch_size': min(4, hardware_profile.cpu_cores),
            'thread_count': max(2, hardware_profile.cpu_threads // 2),
            'memory_limit_mb': hardware_profile.memory_total_gb * 1024 * 0.6,
            'enable_multicore': hardware_profile.cpu_cores > 2,
            'enable_cache': True,
            'cache_size_mb': min(512, hardware_profile.memory_total_gb * 50)
        }
    
    def should_adjust(self, 
                     current_metrics: PerformanceMetrics,
                     baseline: PerformanceBaseline) -> bool:
        """平衡策略的调整判断"""
        # 综合考虑FPS和资源使用
        fps_ratio = current_metrics.fps / baseline.baseline_fps
        cpu_high = current_metrics.cpu_usage > 85
        memory_high = current_metrics.memory_usage_mb > baseline.baseline_memory_usage * 1.2
        
        return fps_ratio < 0.7 or cpu_high or memory_high


class PowerSaveStrategy(OptimizationStrategy_Interface):
    """节能策略"""
    
    def get_optimal_config(self, 
                          hardware_profile: HardwareProfile,
                          current_metrics: PerformanceMetrics) -> Dict[str, Any]:
        """获取节能配置"""
        return {
            'batch_size': min(2, hardware_profile.cpu_cores // 2),
            'thread_count': min(2, hardware_profile.cpu_threads // 4),
            'memory_limit_mb': hardware_profile.memory_total_gb * 1024 * 0.4,
            'enable_multicore': False,
            'enable_cache': True,
            'cache_size_mb': min(256, hardware_profile.memory_total_gb * 25)
        }
    
    def should_adjust(self, 
                     current_metrics: PerformanceMetrics,
                     baseline: PerformanceBaseline) -> bool:
        """节能策略的调整判断"""
        # 主要关注资源使用，对性能要求较低
        return current_metrics.cpu_usage > 60 or current_metrics.memory_usage_mb > baseline.baseline_memory_usage * 1.1


class AdaptiveOptimizer:
    """自适应性能优化器
    
    提供硬件检测、实时负载监控、性能基准测试和自动优化功能。
    """
    
    def __init__(self,
                 performance_monitor: Optional[PerformanceMonitor] = None,
                 resource_manager: Optional[ResourceManager] = None,
                 cpu_optimizer: Optional[CPUOptimizer] = None,
                 exception_handler: Optional[ExceptionHandler] = None):
        """初始化自适应优化器
        
        Args:
            performance_monitor: 性能监控器
            resource_manager: 资源管理器
            cpu_optimizer: CPU优化器
            exception_handler: 异常处理器
        """
        self.performance_monitor = performance_monitor
        self.resource_manager = resource_manager
        self.cpu_optimizer = cpu_optimizer
        self.exception_handler = exception_handler
        self.logger = logging.getLogger(__name__)
        
        # 硬件配置
        self.hardware_profile: Optional[HardwareProfile] = None
        
        # 优化配置
        self.optimization_config = OptimizationConfig()
        
        # 优化策略
        self._strategies = {
            OptimizationStrategy.PERFORMANCE: PerformanceStrategy(),
            OptimizationStrategy.BALANCED: BalancedStrategy(),
            OptimizationStrategy.POWER_SAVE: PowerSaveStrategy()
        }
        
        # 性能基线
        self.performance_baseline: Optional[PerformanceBaseline] = None
        self._baseline_samples: List[PerformanceMetrics] = []
        self._baseline_sample_count = 50  # 建立基线需要的样本数
        
        # 基准测试结果
        self._benchmark_results: List[BenchmarkResult] = []
        
        # 自适应调整
        self._optimization_active = False
        self._optimization_thread: Optional[threading.Thread] = None
        self._optimization_lock = threading.RLock()
        self._last_adjustment_time = 0.0
        
        # 性能退化检测
        self._degradation_detected = False
        self._recovery_attempts = 0
        self._last_recovery_time = 0.0
        
        # 用户自定义策略
        self._custom_strategy: Optional[Callable] = None
        
        # 初始化
        self._detect_hardware()
        
        self.logger.info("自适应优化器已初始化")
    
    def _detect_hardware(self) -> None:
        """检测硬件配置"""
        try:
            # CPU信息
            cpu_info = self._get_cpu_info()
            
            # 内存信息
            memory_info = psutil.virtual_memory()
            
            # 磁盘信息
            disk_info = self._get_disk_info()
            
            # GPU信息
            gpu_info = self._get_gpu_info()
            
            # 硬件类型检测
            hardware_type = self._detect_hardware_type()
            
            self.hardware_profile = HardwareProfile(
                cpu_model=cpu_info['model'],
                cpu_cores=cpu_info['cores'],
                cpu_threads=cpu_info['threads'],
                cpu_base_frequency=cpu_info['base_freq'],
                cpu_max_frequency=cpu_info['max_freq'],
                memory_total_gb=memory_info.total / (1024**3),
                memory_available_gb=memory_info.available / (1024**3),
                disk_type=disk_info['type'],
                disk_total_gb=disk_info['total_gb'],
                disk_available_gb=disk_info['available_gb'],
                gpu_available=gpu_info['available'],
                gpu_model=gpu_info.get('model'),
                gpu_memory_gb=gpu_info.get('memory_gb'),
                hardware_type=hardware_type,
                thermal_design_power=cpu_info.get('tdp')
            )
            
            performance_score = self.hardware_profile.get_performance_score()
            
            self.logger.info(f"硬件检测完成 - CPU: {cpu_info['model']}, "
                           f"核心数: {cpu_info['cores']}, 内存: {memory_info.total / (1024**3):.1f}GB, "
                           f"性能评分: {performance_score:.1f}")
            
        except Exception as e:
            self.logger.error(f"硬件检测失败: {str(e)}")
            if self.exception_handler:
                self.exception_handler.handle_exception(e, "AdaptiveOptimizer._detect_hardware")
    
    def _get_cpu_info(self) -> Dict[str, Any]:
        """获取CPU信息"""
        try:
            # 基本信息
            cpu_count = psutil.cpu_count(logical=False)  # 物理核心数
            cpu_threads = psutil.cpu_count(logical=True)  # 逻辑核心数
            
            # 频率信息
            cpu_freq = psutil.cpu_freq()
            base_freq = cpu_freq.current / 1000 if cpu_freq else 2.0  # 转换为GHz
            max_freq = cpu_freq.max / 1000 if cpu_freq and cpu_freq.max else base_freq * 1.2
            
            # CPU型号
            cpu_model = "Unknown CPU"
            try:
                if platform.system() == "Windows":
                    import winreg
                    key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, 
                                       r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
                    cpu_model = winreg.QueryValueEx(key, "ProcessorNameString")[0]
                    winreg.CloseKey(key)
                elif platform.system() == "Linux":
                    with open("/proc/cpuinfo", "r") as f:
                        for line in f:
                            if "model name" in line:
                                cpu_model = line.split(":")[1].strip()
                                break
                else:
                    # macOS或其他系统
                    result = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], 
                                          capture_output=True, text=True)
                    if result.returncode == 0:
                        cpu_model = result.stdout.strip()
            except Exception:
                pass
            
            return {
                'model': cpu_model,
                'cores': cpu_count,
                'threads': cpu_threads,
                'base_freq': base_freq,
                'max_freq': max_freq
            }
            
        except Exception as e:
            self.logger.warning(f"获取CPU信息失败: {str(e)}")
            return {
                'model': 'Unknown CPU',
                'cores': 2,
                'threads': 4,
                'base_freq': 2.0,
                'max_freq': 2.4
            }
    
    def _get_disk_info(self) -> Dict[str, Any]:
        """获取磁盘信息"""
        try:
            # 获取当前目录所在磁盘的信息
            disk_usage = psutil.disk_usage('.')
            
            # 检测磁盘类型（SSD/HDD）
            disk_type = "HDD"  # 默认为HDD
            
            try:
                if platform.system() == "Windows":
                    # Windows下检测SSD
                    result = subprocess.run(
                        ["wmic", "diskdrive", "get", "MediaType", "/format:csv"],
                        capture_output=True, text=True, timeout=5
                    )
                    if "SSD" in result.stdout:
                        disk_type = "SSD"
                elif platform.system() == "Linux":
                    # Linux下检测SSD
                    try:
                        with open("/sys/block/sda/queue/rotational", "r") as f:
                            if f.read().strip() == "0":
                                disk_type = "SSD"
                    except Exception:
                        pass
            except Exception:
                pass
            
            return {
                'type': disk_type,
                'total_gb': disk_usage.total / (1024**3),
                'available_gb': disk_usage.free / (1024**3)
            }
            
        except Exception as e:
            self.logger.warning(f"获取磁盘信息失败: {str(e)}")
            return {
                'type': 'HDD',
                'total_gb': 100.0,
                'available_gb': 50.0
            }
    
    def _get_gpu_info(self) -> Dict[str, Any]:
        """获取GPU信息"""
        try:
            # 尝试检测NVIDIA GPU
            try:
                result = subprocess.run(
                    ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=5
                )
                if result.returncode == 0:
                    lines = result.stdout.strip().split('\n')
                    if lines and lines[0]:
                        parts = lines[0].split(',')
                        return {
                            'available': True,
                            'model': parts[0].strip(),
                            'memory_gb': float(parts[1].strip()) / 1024
                        }
            except Exception:
                pass
            
            # 尝试检测AMD GPU或集成显卡
            # 这里可以添加更多GPU检测逻辑
            
            return {'available': False}
            
        except Exception as e:
            self.logger.warning(f"获取GPU信息失败: {str(e)}")
            return {'available': False}
    
    def _detect_hardware_type(self) -> HardwareType:
        """检测硬件类型"""
        try:
            # 基于系统信息判断硬件类型
            system_info = platform.uname()
            
            # 检查是否为服务器
            if "server" in system_info.node.lower() or "srv" in system_info.node.lower():
                return HardwareType.SERVER
            
            # 检查是否为笔记本
            try:
                if platform.system() == "Windows":
                    result = subprocess.run(
                        ["wmic", "computersystem", "get", "PCSystemType", "/format:csv"],
                        capture_output=True, text=True, timeout=5
                    )
                    if "2" in result.stdout:  # 2表示笔记本
                        return HardwareType.LAPTOP
                elif platform.system() == "Linux":
                    # 检查电池信息
                    if os.path.exists("/sys/class/power_supply/BAT0"):
                        return HardwareType.LAPTOP
            except Exception:
                pass
            
            # 默认为桌面
            return HardwareType.DESKTOP
            
        except Exception as e:
            self.logger.warning(f"检测硬件类型失败: {str(e)}")
            return HardwareType.UNKNOWN
    
    def start_adaptive_optimization(self) -> None:
        """启动自适应优化"""
        with self._optimization_lock:
            if self._optimization_active:
                return
            
            self._optimization_active = True
            self._optimization_thread = threading.Thread(
                target=self._optimization_loop,
                name="AdaptiveOptimizer",
                daemon=True
            )
            self._optimization_thread.start()
            
            self.logger.info("自适应优化已启动")
    
    def stop_adaptive_optimization(self) -> None:
        """停止自适应优化"""
        with self._optimization_lock:
            if not self._optimization_active:
                return
            
            self._optimization_active = False
            
            if self._optimization_thread and self._optimization_thread.is_alive():
                self._optimization_thread.join(timeout=2.0)
            
            self.logger.info("自适应优化已停止")
    
    def _optimization_loop(self) -> None:
        """优化循环"""
        while self._optimization_active:
            try:
                # 获取当前性能指标
                if not self.performance_monitor:
                    time.sleep(self.optimization_config.adjustment_interval)
                    continue
                
                current_metrics = self.performance_monitor.get_current_metrics()
                
                # 建立性能基线
                if not self.performance_baseline:
                    self._update_baseline(current_metrics)
                else:
                    # 检查是否需要优化调整
                    if self._should_optimize(current_metrics):
                        self._perform_optimization(current_metrics)
                    
                    # 检查性能退化
                    if self._detect_performance_degradation(current_metrics):
                        self._handle_performance_degradation(current_metrics)
                
                # 休眠
                time.sleep(self.optimization_config.adjustment_interval)
                
            except Exception as e:
                self.logger.error(f"优化循环出错: {str(e)}")
                if self.exception_handler:
                    self.exception_handler.handle_exception(e, "AdaptiveOptimizer._optimization_loop")
                time.sleep(self.optimization_config.adjustment_interval)
    
    def _update_baseline(self, metrics: PerformanceMetrics) -> None:
        """更新性能基线"""
        self._baseline_samples.append(metrics)
        
        if len(self._baseline_samples) >= self._baseline_sample_count:
            # 计算基线指标
            fps_values = [m.fps for m in self._baseline_samples if m.fps > 0]
            cpu_values = [m.cpu_usage for m in self._baseline_samples]
            memory_values = [m.memory_usage_mb for m in self._baseline_samples]
            inference_values = [m.inference_time_ms for m in self._baseline_samples if m.inference_time_ms > 0]
            
            if fps_values and cpu_values and memory_values:
                self.performance_baseline = PerformanceBaseline(
                    baseline_fps=np.mean(fps_values),
                    baseline_cpu_usage=np.mean(cpu_values),
                    baseline_memory_usage=np.mean(memory_values),
                    baseline_inference_time=np.mean(inference_values) if inference_values else 0.0,
                    sample_count=len(self._baseline_samples)
                )
                
                self.logger.info(f"性能基线已建立 - FPS: {self.performance_baseline.baseline_fps:.1f}, "
                               f"CPU: {self.performance_baseline.baseline_cpu_usage:.1f}%, "
                               f"内存: {self.performance_baseline.baseline_memory_usage:.1f}MB")
                
                # 清理样本数据
                self._baseline_samples.clear()
    
    def _should_optimize(self, current_metrics: PerformanceMetrics) -> bool:
        """判断是否需要优化"""
        if not self.performance_baseline:
            return False
        
        # 检查调整间隔
        current_time = time.time()
        if current_time - self._last_adjustment_time < self.optimization_config.adjustment_interval:
            return False
        
        # 使用当前策略判断
        strategy = self._get_current_strategy()
        return strategy.should_adjust(current_metrics, self.performance_baseline)
    
    def _perform_optimization(self, current_metrics: PerformanceMetrics) -> None:
        """执行优化调整"""
        try:
            if not self.hardware_profile:
                return
            
            # 获取优化配置
            strategy = self._get_current_strategy()
            optimal_config = strategy.get_optimal_config(self.hardware_profile, current_metrics)
            
            # 应用用户自定义配置
            if self.optimization_config.custom_batch_size:
                optimal_config['batch_size'] = self.optimization_config.custom_batch_size
            if self.optimization_config.custom_thread_count:
                optimal_config['thread_count'] = self.optimization_config.custom_thread_count
            if self.optimization_config.custom_memory_limit:
                optimal_config['memory_limit_mb'] = self.optimization_config.custom_memory_limit
            
            # 应用优化配置
            self._apply_optimization_config(optimal_config)
            
            self._last_adjustment_time = time.time()
            
            self.logger.info(f"已应用优化配置: {optimal_config}")
            
        except Exception as e:
            self.logger.error(f"执行优化失败: {str(e)}")
            if self.exception_handler:
                self.exception_handler.handle_exception(e, "AdaptiveOptimizer._perform_optimization")
    
    def _apply_optimization_config(self, config: Dict[str, Any]) -> None:
        """应用优化配置"""
        try:
            # 调整资源管理器
            if self.resource_manager and 'thread_count' in config:
                self.resource_manager.adjust_thread_pool_size(config['thread_count'])
            
            # 调整CPU优化器
            if self.cpu_optimizer:
                # 这里可以添加CPU优化器的配置调整
                pass
            
            # 其他组件的配置调整可以在这里添加
            
        except Exception as e:
            self.logger.error(f"应用优化配置失败: {str(e)}")
    
    def _detect_performance_degradation(self, current_metrics: PerformanceMetrics) -> bool:
        """检测性能退化"""
        if not self.performance_baseline:
            return False
        
        # 计算性能比率
        fps_ratio = current_metrics.fps / self.performance_baseline.baseline_fps if self.performance_baseline.baseline_fps > 0 else 1.0
        
        # 检查是否低于退化阈值
        degradation_detected = fps_ratio < self.optimization_config.degradation_threshold
        
        if degradation_detected and not self._degradation_detected:
            self._degradation_detected = True
            self.logger.warning(f"检测到性能退化 - 当前FPS: {current_metrics.fps:.1f}, "
                              f"基线FPS: {self.performance_baseline.baseline_fps:.1f}, "
                              f"比率: {fps_ratio:.2f}")
        elif not degradation_detected and self._degradation_detected:
            self._degradation_detected = False
            self._recovery_attempts = 0
            self.logger.info("性能已恢复正常")
        
        return degradation_detected
    
    def _handle_performance_degradation(self, current_metrics: PerformanceMetrics) -> None:
        """处理性能退化"""
        current_time = time.time()
        
        # 检查恢复尝试间隔
        if current_time - self._last_recovery_time < 60.0:  # 1分钟间隔
            return
        
        if self._recovery_attempts >= self.optimization_config.recovery_attempts:
            self.logger.warning("已达到最大恢复尝试次数，停止自动恢复")
            return
        
        try:
            self._recovery_attempts += 1
            self._last_recovery_time = current_time
            
            self.logger.info(f"开始性能恢复尝试 ({self._recovery_attempts}/{self.optimization_config.recovery_attempts})")
            
            # 多级恢复策略
            recovery_config = self._get_recovery_config(self._recovery_attempts, current_metrics)
            
            self._apply_optimization_config(recovery_config)
            
            self.logger.info(f"已应用恢复配置: {recovery_config}")
            
            # 触发恢复事件（如果有事件总线）
            self._notify_performance_recovery(self._recovery_attempts, recovery_config)
            
        except Exception as e:
            self.logger.error(f"性能恢复失败: {str(e)}")
    
    def _get_recovery_config(self, attempt: int, current_metrics: PerformanceMetrics) -> Dict[str, Any]:
        """获取恢复配置
        
        Args:
            attempt: 恢复尝试次数
            current_metrics: 当前性能指标
            
        Returns:
            恢复配置
        """
        if not self.hardware_profile:
            return {
                'batch_size': max(1, 4 - attempt),
                'thread_count': max(1, 4 - attempt),
                'memory_limit_mb': 512
            }
        
        # 基于尝试次数的递进式恢复
        if attempt == 1:
            # 第一次尝试：轻微调整
            return {
                'batch_size': max(1, self.optimization_config.custom_batch_size or 3),
                'thread_count': max(2, self.hardware_profile.cpu_threads // 2),
                'memory_limit_mb': self.hardware_profile.memory_total_gb * 1024 * 0.6,
                'enable_cache': True,
                'cache_size_mb': 256
            }
        elif attempt == 2:
            # 第二次尝试：中等调整
            return {
                'batch_size': max(1, 2),
                'thread_count': max(1, self.hardware_profile.cpu_threads // 3),
                'memory_limit_mb': self.hardware_profile.memory_total_gb * 1024 * 0.4,
                'enable_cache': True,
                'cache_size_mb': 128
            }
        else:
            # 第三次及以后：最小配置
            return {
                'batch_size': 1,
                'thread_count': 1,
                'memory_limit_mb': min(512, self.hardware_profile.memory_total_gb * 1024 * 0.3),
                'enable_cache': False,
                'enable_multicore': False
            }
    
    def _notify_performance_recovery(self, attempt: int, config: Dict[str, Any]) -> None:
        """通知性能恢复事件
        
        Args:
            attempt: 恢复尝试次数
            config: 恢复配置
        """
        # 这里可以集成事件总线来通知其他组件
        pass
    
    def force_performance_recovery(self) -> bool:
        """强制执行性能恢复
        
        Returns:
            是否成功执行恢复
        """
        try:
            self.logger.info("执行强制性能恢复")
            
            # 重置恢复计数
            self._recovery_attempts = 0
            self._last_recovery_time = 0.0
            
            # 获取当前指标
            current_metrics = None
            if self.performance_monitor:
                current_metrics = self.performance_monitor.get_current_metrics()
            
            # 执行恢复
            if current_metrics:
                self._handle_performance_degradation(current_metrics)
            else:
                # 使用默认恢复配置
                default_config = self._get_recovery_config(1, None)
                self._apply_optimization_config(default_config)
            
            # 重新建立基线
            self.performance_baseline = None
            self._baseline_samples.clear()
            
            self.logger.info("强制性能恢复完成")
            return True
            
        except Exception as e:
            self.logger.error(f"强制性能恢复失败: {str(e)}")
            return False
    
    def _get_current_strategy(self) -> OptimizationStrategy_Interface:
        """获取当前优化策略"""
        if self.optimization_config.strategy == OptimizationStrategy.CUSTOM and self._custom_strategy:
            # 返回自定义策略包装器
            return self._create_custom_strategy_wrapper()
        else:
            return self._strategies[self.optimization_config.strategy]
    
    def _create_custom_strategy_wrapper(self) -> OptimizationStrategy_Interface:
        """创建自定义策略包装器"""
        class CustomStrategyWrapper(OptimizationStrategy_Interface):
            def __init__(self, custom_func):
                self.custom_func = custom_func
            
            def get_optimal_config(self, hardware_profile, current_metrics):
                return self.custom_func(hardware_profile, current_metrics)
            
            def should_adjust(self, current_metrics, baseline):
                # 简单的调整判断
                return current_metrics.fps < baseline.baseline_fps * 0.8
        
        return CustomStrategyWrapper(self._custom_strategy)
    
    def run_benchmark(self, 
                     test_duration: float = 60.0,
                     test_name: str = "default") -> BenchmarkResult:
        """运行性能基准测试
        
        Args:
            test_duration: 测试持续时间（秒）
            test_name: 测试名称
            
        Returns:
            基准测试结果
        """
        try:
            self.logger.info(f"开始基准测试: {test_name}, 持续时间: {test_duration}秒")
            
            start_time = time.time()
            metrics_samples = []
            
            # 收集测试期间的性能指标
            while time.time() - start_time < test_duration:
                if self.performance_monitor:
                    current_metrics = self.performance_monitor.get_current_metrics()
                    metrics_samples.append(current_metrics)
                
                time.sleep(1.0)  # 每秒采样一次
            
            # 计算测试结果
            if not metrics_samples:
                raise AnalysisSystemException("未收集到性能数据")
            
            # 计算平均值
            avg_fps = np.mean([m.fps for m in metrics_samples if m.fps > 0])
            avg_cpu = np.mean([m.cpu_usage for m in metrics_samples])
            avg_memory = np.mean([m.memory_usage_mb for m in metrics_samples])
            avg_inference = np.mean([m.inference_time_ms for m in metrics_samples if m.inference_time_ms > 0])
            avg_throughput = np.mean([m.throughput_fps for m in metrics_samples if m.throughput_fps > 0])
            
            # 计算综合评分
            score = self._calculate_benchmark_score(avg_fps, avg_cpu, avg_memory, avg_inference)
            
            result = BenchmarkResult(
                test_name=test_name,
                duration_seconds=test_duration,
                fps=avg_fps,
                cpu_usage=avg_cpu,
                memory_usage_mb=avg_memory,
                inference_time_ms=avg_inference,
                throughput=avg_throughput,
                score=score
            )
            
            self._benchmark_results.append(result)
            
            self.logger.info(f"基准测试完成 - FPS: {avg_fps:.1f}, CPU: {avg_cpu:.1f}%, "
                           f"内存: {avg_memory:.1f}MB, 评分: {score:.1f}")
            
            return result
            
        except Exception as e:
            self.logger.error(f"基准测试失败: {str(e)}")
            if self.exception_handler:
                self.exception_handler.handle_exception(e, "AdaptiveOptimizer.run_benchmark")
            raise
    
    def _calculate_benchmark_score(self, 
                                 fps: float,
                                 cpu_usage: float,
                                 memory_usage_mb: float,
                                 inference_time_ms: float) -> float:
        """计算基准测试评分"""
        # 基础FPS分数
        fps_score = min(100, fps * 2)  # FPS越高分数越高
        
        # CPU效率分数（使用率适中最好）
        if cpu_usage < 30:
            cpu_score = cpu_usage * 2  # 使用率太低扣分
        elif cpu_usage < 70:
            cpu_score = 100  # 理想使用率
        else:
            cpu_score = max(0, 100 - (cpu_usage - 70) * 2)  # 使用率过高扣分
        
        # 内存效率分数
        memory_score = max(0, 100 - memory_usage_mb / 10)  # 内存使用越少分数越高
        
        # 推理时间分数
        inference_score = max(0, 100 - inference_time_ms / 2)  # 推理时间越短分数越高
        
        # 综合评分
        total_score = (fps_score * 0.4 + cpu_score * 0.3 + 
                      memory_score * 0.2 + inference_score * 0.1)
        
        return min(100, max(0, total_score))
    
    def set_optimization_strategy(self, strategy: OptimizationStrategy) -> None:
        """设置优化策略"""
        self.optimization_config.strategy = strategy
        self.logger.info(f"优化策略已设置为: {strategy.value}")
    
    def set_custom_strategy(self, strategy_func: Callable) -> None:
        """设置自定义优化策略
        
        Args:
            strategy_func: 自定义策略函数，接受(hardware_profile, current_metrics)参数，返回配置字典
        """
        self._custom_strategy = strategy_func
        self.optimization_config.strategy = OptimizationStrategy.CUSTOM
        self.logger.info("已设置自定义优化策略")
    
    def get_hardware_profile(self) -> Optional[HardwareProfile]:
        """获取硬件配置信息"""
        return self.hardware_profile
    
    def get_performance_baseline(self) -> Optional[PerformanceBaseline]:
        """获取性能基线"""
        return self.performance_baseline
    
    def get_benchmark_results(self) -> List[BenchmarkResult]:
        """获取基准测试结果"""
        return self._benchmark_results.copy()
    
    def get_optimization_status(self) -> Dict[str, Any]:
        """获取优化状态信息"""
        return {
            'active': self._optimization_active,
            'strategy': self.optimization_config.strategy.value,
            'hardware_detected': self.hardware_profile is not None,
            'baseline_established': self.performance_baseline is not None,
            'degradation_detected': self._degradation_detected,
            'recovery_attempts': self._recovery_attempts,
            'last_adjustment_time': self._last_adjustment_time,
            'benchmark_count': len(self._benchmark_results)
        }
    
    def export_optimization_report(self, filepath: str) -> bool:
        """导出优化报告
        
        Args:
            filepath: 报告文件路径
            
        Returns:
            是否成功导出
        """
        try:
            report_data = {
                'hardware_profile': {
                    'cpu_model': self.hardware_profile.cpu_model if self.hardware_profile else 'Unknown',
                    'cpu_cores': self.hardware_profile.cpu_cores if self.hardware_profile else 0,
                    'memory_gb': self.hardware_profile.memory_total_gb if self.hardware_profile else 0,
                    'performance_score': self.hardware_profile.get_performance_score() if self.hardware_profile else 0
                },
                'performance_baseline': {
                    'fps': self.performance_baseline.baseline_fps if self.performance_baseline else 0,
                    'cpu_usage': self.performance_baseline.baseline_cpu_usage if self.performance_baseline else 0,
                    'memory_usage': self.performance_baseline.baseline_memory_usage if self.performance_baseline else 0
                },
                'optimization_config': {
                    'strategy': self.optimization_config.strategy.value,
                    'target_fps': self.optimization_config.target_fps,
                    'max_cpu_usage': self.optimization_config.max_cpu_usage,
                    'max_memory_usage': self.optimization_config.max_memory_usage
                },
                'benchmark_results': [
                    {
                        'test_name': result.test_name,
                        'fps': result.fps,
                        'cpu_usage': result.cpu_usage,
                        'memory_usage_mb': result.memory_usage_mb,
                        'score': result.score,
                        'timestamp': result.timestamp
                    }
                    for result in self._benchmark_results
                ],
                'optimization_status': self.get_optimization_status(),
                'export_time': time.time()
            }
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(report_data, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"优化报告已导出到: {filepath}")
            return True
            
        except Exception as e:
            self.logger.error(f"导出优化报告失败: {str(e)}")
            return False
    
    def get_optimization_recommendations(self) -> List[Dict[str, Any]]:
        """获取优化建议
        
        Returns:
            优化建议列表
        """
        recommendations = []
        
        try:
            if not self.hardware_profile or not self.performance_baseline:
                return recommendations
            
            # 获取当前性能指标
            current_metrics = None
            if self.performance_monitor:
                current_metrics = self.performance_monitor.get_current_metrics()
            
            if not current_metrics:
                return recommendations
            
            # 分析性能瓶颈并生成建议
            
            # CPU使用率建议
            if current_metrics.cpu_usage > 85:
                recommendations.append({
                    'category': 'cpu',
                    'priority': 'high',
                    'title': 'CPU使用率过高',
                    'description': f'当前CPU使用率 {current_metrics.cpu_usage:.1f}%，建议减少线程数或批处理大小',
                    'suggested_action': '减少线程数到 {} 或批处理大小到 {}'.format(
                        max(1, self.hardware_profile.cpu_threads // 2),
                        max(1, current_metrics.batch_size - 1)
                    ),
                    'estimated_improvement': '降低CPU使用率 15-25%'
                })
            elif current_metrics.cpu_usage < 30:
                recommendations.append({
                    'category': 'cpu',
                    'priority': 'medium',
                    'title': 'CPU利用率不足',
                    'description': f'当前CPU使用率 {current_metrics.cpu_usage:.1f}%，可以增加并行度',
                    'suggested_action': '增加线程数到 {} 或批处理大小到 {}'.format(
                        min(self.hardware_profile.cpu_threads, current_metrics.batch_size + 2),
                        min(8, current_metrics.batch_size + 1)
                    ),
                    'estimated_improvement': '提升处理性能 10-20%'
                })
            
            # 内存使用建议
            memory_usage_ratio = current_metrics.memory_usage_mb / (self.hardware_profile.memory_total_gb * 1024)
            if memory_usage_ratio > 0.8:
                recommendations.append({
                    'category': 'memory',
                    'priority': 'high',
                    'title': '内存使用率过高',
                    'description': f'当前内存使用 {current_metrics.memory_usage_mb:.1f}MB ({memory_usage_ratio*100:.1f}%)',
                    'suggested_action': '减少缓存大小或批处理大小',
                    'estimated_improvement': '降低内存使用 20-30%'
                })
            
            # FPS性能建议
            if self.performance_baseline:
                fps_ratio = current_metrics.fps / self.performance_baseline.baseline_fps
                if fps_ratio < 0.8:
                    recommendations.append({
                        'category': 'performance',
                        'priority': 'high',
                        'title': 'FPS性能下降',
                        'description': f'当前FPS {current_metrics.fps:.1f}，比基线低 {(1-fps_ratio)*100:.1f}%',
                        'suggested_action': '检查系统负载，考虑调整优化策略',
                        'estimated_improvement': '恢复到基线性能水平'
                    })
            
            # 推理时间建议
            if current_metrics.inference_time_ms > 100:  # 超过100ms认为较慢
                recommendations.append({
                    'category': 'inference',
                    'priority': 'medium',
                    'title': '推理时间较长',
                    'description': f'当前推理时间 {current_metrics.inference_time_ms:.1f}ms',
                    'suggested_action': '考虑启用GPU加速或优化模型',
                    'estimated_improvement': '减少推理时间 30-50%'
                })
            
            # 硬件特定建议
            if self.hardware_profile.gpu_available and not self._is_using_gpu():
                recommendations.append({
                    'category': 'hardware',
                    'priority': 'medium',
                    'title': '未使用GPU加速',
                    'description': '检测到GPU但未启用GPU加速',
                    'suggested_action': '启用GPU推理以提升性能',
                    'estimated_improvement': '提升推理性能 2-5倍'
                })
            
            return recommendations
            
        except Exception as e:
            self.logger.error(f"生成优化建议失败: {str(e)}")
            return recommendations
    
    def _is_using_gpu(self) -> bool:
        """检查是否正在使用GPU"""
        # 这里需要根据实际的检测模块实现来判断
        # 暂时返回False，实际实现时需要检查检测模块的设备配置
        return False
    
    def auto_tune_performance(self, duration_seconds: float = 300.0) -> Dict[str, Any]:
        """自动性能调优
        
        Args:
            duration_seconds: 调优持续时间
            
        Returns:
            调优结果
        """
        try:
            self.logger.info(f"开始自动性能调优，持续时间: {duration_seconds}秒")
            
            start_time = time.time()
            best_config = None
            best_score = 0.0
            
            # 测试配置列表
            test_configs = self._generate_test_configs()
            
            results = []
            
            for i, config in enumerate(test_configs):
                if time.time() - start_time > duration_seconds:
                    break
                
                self.logger.info(f"测试配置 {i+1}/{len(test_configs)}: {config}")
                
                # 应用配置
                self._apply_optimization_config(config)
                
                # 等待配置生效
                time.sleep(10.0)
                
                # 运行短期基准测试
                benchmark_result = self.run_benchmark(30.0, f"auto_tune_{i}")
                
                results.append({
                    'config': config,
                    'result': benchmark_result
                })
                
                # 更新最佳配置
                if benchmark_result.score > best_score:
                    best_score = benchmark_result.score
                    best_config = config
                
                self.logger.info(f"配置评分: {benchmark_result.score:.1f}")
            
            # 应用最佳配置
            if best_config:
                self._apply_optimization_config(best_config)
                self.logger.info(f"自动调优完成，最佳配置: {best_config}, 评分: {best_score:.1f}")
            
            return {
                'success': True,
                'best_config': best_config,
                'best_score': best_score,
                'test_results': results,
                'duration': time.time() - start_time
            }
            
        except Exception as e:
            self.logger.error(f"自动性能调优失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _generate_test_configs(self) -> List[Dict[str, Any]]:
        """生成测试配置列表"""
        if not self.hardware_profile:
            return []
        
        configs = []
        
        # 基于硬件配置生成测试参数
        batch_sizes = [1, 2, 4, 6, 8] if self.hardware_profile.cpu_cores >= 4 else [1, 2, 4]
        thread_counts = [1, 2, 4, self.hardware_profile.cpu_threads] if self.hardware_profile.cpu_threads > 1 else [1]
        memory_limits = [512, 1024, 2048] if self.hardware_profile.memory_total_gb > 4 else [512, 1024]
        
        # 生成配置组合
        for batch_size in batch_sizes:
            for thread_count in thread_counts:
                for memory_limit in memory_limits:
                    if memory_limit <= self.hardware_profile.memory_total_gb * 1024 * 0.8:
                        configs.append({
                            'batch_size': batch_size,
                            'thread_count': thread_count,
                            'memory_limit_mb': memory_limit,
                            'enable_multicore': thread_count > 1,
                            'enable_cache': True,
                            'cache_size_mb': min(512, memory_limit // 2)
                        })
        
        # 限制配置数量
        return configs[:10]  # 最多测试10个配置
    
    def reset_to_defaults(self) -> None:
        """重置到默认配置"""
        try:
            self.logger.info("重置优化器到默认配置")
            
            # 重置优化配置
            self.optimization_config = OptimizationConfig()
            
            # 重置性能基线
            self.performance_baseline = None
            self._baseline_samples.clear()
            
            # 重置恢复状态
            self._degradation_detected = False
            self._recovery_attempts = 0
            self._last_recovery_time = 0.0
            
            # 应用默认配置
            if self.hardware_profile:
                default_config = {
                    'batch_size': min(4, self.hardware_profile.cpu_cores),
                    'thread_count': min(4, self.hardware_profile.cpu_threads),
                    'memory_limit_mb': min(1024, self.hardware_profile.memory_total_gb * 1024 * 0.5),
                    'enable_multicore': self.hardware_profile.cpu_cores > 1,
                    'enable_cache': True,
                    'cache_size_mb': 512
                }
                self._apply_optimization_config(default_config)
            
            self.logger.info("已重置到默认配置")
            
        except Exception as e:
            self.logger.error(f"重置配置失败: {str(e)}")
    
    def get_performance_trend(self, duration_minutes: int = 60) -> Dict[str, Any]:
        """获取性能趋势分析
        
        Args:
            duration_minutes: 分析时间段（分钟）
            
        Returns:
            性能趋势数据
        """
        try:
            if not self.performance_monitor:
                return {}
            
            # 获取历史数据
            history = self.performance_monitor.get_metrics_history(duration_minutes * 60)
            
            if len(history) < 10:  # 数据不足
                return {'insufficient_data': True}
            
            # 计算趋势
            fps_values = [m.fps for m in history if m.fps > 0]
            cpu_values = [m.cpu_usage for m in history]
            memory_values = [m.memory_usage_mb for m in history]
            
            if not fps_values:
                return {'insufficient_data': True}
            
            # 计算趋势斜率（简单线性回归）
            def calculate_trend(values):
                if len(values) < 2:
                    return 0.0
                n = len(values)
                x_sum = sum(range(n))
                y_sum = sum(values)
                xy_sum = sum(i * values[i] for i in range(n))
                x2_sum = sum(i * i for i in range(n))
                
                slope = (n * xy_sum - x_sum * y_sum) / (n * x2_sum - x_sum * x_sum)
                return slope
            
            fps_trend = calculate_trend(fps_values)
            cpu_trend = calculate_trend(cpu_values)
            memory_trend = calculate_trend(memory_values)
            
            # 分析趋势
            trend_analysis = {
                'fps': {
                    'trend': 'improving' if fps_trend > 0.1 else 'declining' if fps_trend < -0.1 else 'stable',
                    'slope': fps_trend,
                    'current': fps_values[-1],
                    'average': sum(fps_values) / len(fps_values)
                },
                'cpu': {
                    'trend': 'increasing' if cpu_trend > 0.5 else 'decreasing' if cpu_trend < -0.5 else 'stable',
                    'slope': cpu_trend,
                    'current': cpu_values[-1],
                    'average': sum(cpu_values) / len(cpu_values)
                },
                'memory': {
                    'trend': 'increasing' if memory_trend > 1.0 else 'decreasing' if memory_trend < -1.0 else 'stable',
                    'slope': memory_trend,
                    'current': memory_values[-1],
                    'average': sum(memory_values) / len(memory_values)
                },
                'duration_minutes': duration_minutes,
                'sample_count': len(history)
            }
            
            return trend_analysis
            
        except Exception as e:
            self.logger.error(f"获取性能趋势失败: {str(e)}")
            return {'error': str(e)}
    def shutdown(self) -> None:
        """关闭自适应优化器"""
        try:
            self.logger.info("正在关闭自适应优化器...")
            
            # 停止优化
            self.stop_adaptive_optimization()
            
            # 清理数据
            with self._optimization_lock:
                self._baseline_samples.clear()
                self._benchmark_results.clear()
            
            self.logger.info("自适应优化器已关闭")
            
        except Exception as e:
            self.logger.error(f"关闭自适应优化器时出错: {str(e)}")