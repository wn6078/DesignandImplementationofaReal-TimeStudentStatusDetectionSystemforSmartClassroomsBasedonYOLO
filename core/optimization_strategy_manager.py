# -*- coding: utf-8 -*-
"""
优化策略管理器

支持用户自定义性能优化策略和策略配置管理。
需求 12.4: 支持用户自定义性能优化策略
需求 12.5: 实现性能退化检测和自动恢复机制
"""

import logging
import json
import os
from typing import Dict, Any, Optional, List, Callable, Union
from dataclasses import dataclass, field, asdict
from enum import Enum
from abc import ABC, abstractmethod
import time

from utils.exception_handler import ExceptionHandler
from utils.exceptions import AnalysisSystemException
from core.adaptive_optimizer import HardwareProfile, OptimizationStrategy_Interface, PerformanceBaseline
from core.performance_monitor import PerformanceMetrics


class StrategyType(Enum):
    """策略类型枚举"""
    BUILTIN = "builtin"      # 内置策略
    USER_DEFINED = "user_defined"  # 用户定义策略
    TEMPLATE = "template"    # 模板策略


@dataclass
class StrategyRule:
    """策略规则"""
    name: str
    condition: str  # 条件表达式，如 "fps < 20" 或 "cpu_usage > 80"
    action: str     # 动作类型：adjust_batch_size, adjust_threads, adjust_memory等
    value: Union[int, float, str]  # 调整值
    priority: int = 1  # 优先级，数字越小优先级越高
    enabled: bool = True
    description: str = ""


@dataclass
class CustomOptimizationStrategy:
    """自定义优化策略"""
    name: str
    description: str
    strategy_type: StrategyType
    rules: List[StrategyRule] = field(default_factory=list)
    base_config: Dict[str, Any] = field(default_factory=dict)
    created_time: float = field(default_factory=time.time)
    modified_time: float = field(default_factory=time.time)
    author: str = "user"
    version: str = "1.0"
    enabled: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CustomOptimizationStrategy':
        """从字典创建"""
        rules = [StrategyRule(**rule_data) for rule_data in data.get('rules', [])]
        data['rules'] = rules
        data['strategy_type'] = StrategyType(data.get('strategy_type', 'user_defined'))
        return cls(**data)


class StrategyConditionEvaluator:
    """策略条件评估器"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # 安全的评估环境
        self._safe_globals = {
            '__builtins__': {},
            'min': min,
            'max': max,
            'abs': abs,
            'round': round
        }
    
    def evaluate_condition(self, 
                          condition: str,
                          metrics: PerformanceMetrics,
                          hardware: HardwareProfile,
                          baseline: Optional[PerformanceBaseline] = None) -> bool:
        """评估条件表达式
        
        Args:
            condition: 条件表达式
            metrics: 当前性能指标
            hardware: 硬件配置
            baseline: 性能基线
            
        Returns:
            条件是否满足
        """
        try:
            # 构建评估上下文
            context = self._build_evaluation_context(metrics, hardware, baseline)
            
            # 安全评估表达式
            result = eval(condition, self._safe_globals, context)
            
            return bool(result)
            
        except Exception as e:
            self.logger.error(f"条件评估失败: {condition}, 错误: {str(e)}")
            return False
    
    def _build_evaluation_context(self, 
                                 metrics: PerformanceMetrics,
                                 hardware: HardwareProfile,
                                 baseline: Optional[PerformanceBaseline]) -> Dict[str, Any]:
        """构建评估上下文"""
        context = {
            # 性能指标
            'fps': metrics.fps,
            'cpu_usage': metrics.cpu_usage,
            'memory_usage_mb': metrics.memory_usage_mb,
            'inference_time_ms': metrics.inference_time_ms,
            'queue_size': metrics.queue_size,
            'batch_size': metrics.batch_size,
            'throughput_fps': metrics.throughput_fps,
            'detection_latency_ms': metrics.detection_latency_ms,
            'tracking_latency_ms': metrics.tracking_latency_ms,
            'database_latency_ms': metrics.database_latency_ms,
            'cache_hit_rate': metrics.cache_hit_rate,
            'active_threads': metrics.active_threads,
            'disk_usage_mb': metrics.disk_usage_mb,
            
            # 硬件信息
            'cpu_cores': hardware.cpu_cores,
            'cpu_threads': hardware.cpu_threads,
            'cpu_max_frequency': hardware.cpu_max_frequency,
            'memory_total_gb': hardware.memory_total_gb,
            'memory_available_gb': hardware.memory_available_gb,
            'gpu_available': hardware.gpu_available,
            'gpu_memory_gb': hardware.gpu_memory_gb or 0,
            
            # 基线对比（如果有）
            'baseline_fps': baseline.baseline_fps if baseline else 0,
            'baseline_cpu_usage': baseline.baseline_cpu_usage if baseline else 0,
            'baseline_memory_usage': baseline.baseline_memory_usage if baseline else 0,
            'baseline_inference_time': baseline.baseline_inference_time if baseline else 0,
        }
        
        # 添加计算字段
        if baseline:
            context.update({
                'fps_ratio': metrics.fps / baseline.baseline_fps if baseline.baseline_fps > 0 else 1.0,
                'cpu_ratio': metrics.cpu_usage / baseline.baseline_cpu_usage if baseline.baseline_cpu_usage > 0 else 1.0,
                'memory_ratio': metrics.memory_usage_mb / baseline.baseline_memory_usage if baseline.baseline_memory_usage > 0 else 1.0,
            })
        
        return context


class UserDefinedStrategy(OptimizationStrategy_Interface):
    """用户定义策略实现"""
    
    def __init__(self, 
                 strategy: CustomOptimizationStrategy,
                 evaluator: StrategyConditionEvaluator):
        self.strategy = strategy
        self.evaluator = evaluator
        self.logger = logging.getLogger(__name__)
    
    def get_optimal_config(self, 
                          hardware_profile: HardwareProfile,
                          current_metrics: PerformanceMetrics) -> Dict[str, Any]:
        """获取最优配置"""
        # 从基础配置开始
        config = self.strategy.base_config.copy()
        
        # 应用规则调整
        for rule in sorted(self.strategy.rules, key=lambda r: r.priority):
            if not rule.enabled:
                continue
            
            try:
                if self.evaluator.evaluate_condition(rule.condition, current_metrics, hardware_profile):
                    self._apply_rule_action(config, rule)
            except Exception as e:
                self.logger.error(f"应用规则失败 [{rule.name}]: {str(e)}")
        
        return config
    
    def should_adjust(self, 
                     current_metrics: PerformanceMetrics,
                     baseline: PerformanceBaseline) -> bool:
        """判断是否需要调整"""
        # 检查是否有任何规则被触发
        for rule in self.strategy.rules:
            if not rule.enabled:
                continue
            
            try:
                # 这里需要硬件信息，但接口没有提供，使用默认值
                dummy_hardware = HardwareProfile(
                    cpu_model="Unknown", cpu_cores=4, cpu_threads=8,
                    cpu_base_frequency=2.0, cpu_max_frequency=2.4,
                    memory_total_gb=8.0, memory_available_gb=4.0,
                    disk_type="SSD", disk_total_gb=500.0, disk_available_gb=250.0,
                    gpu_available=False
                )
                
                if self.evaluator.evaluate_condition(rule.condition, current_metrics, dummy_hardware, baseline):
                    return True
            except Exception as e:
                self.logger.error(f"检查调整条件失败 [{rule.name}]: {str(e)}")
        
        return False
    
    def _apply_rule_action(self, config: Dict[str, Any], rule: StrategyRule) -> None:
        """应用规则动作"""
        action = rule.action.lower()
        value = rule.value
        
        if action == "set_batch_size":
            config['batch_size'] = int(value)
        elif action == "adjust_batch_size":
            current = config.get('batch_size', 4)
            config['batch_size'] = max(1, current + int(value))
        elif action == "set_thread_count":
            config['thread_count'] = int(value)
        elif action == "adjust_thread_count":
            current = config.get('thread_count', 4)
            config['thread_count'] = max(1, current + int(value))
        elif action == "set_memory_limit":
            config['memory_limit_mb'] = float(value)
        elif action == "adjust_memory_limit":
            current = config.get('memory_limit_mb', 1024)
            config['memory_limit_mb'] = max(256, current + float(value))
        elif action == "enable_cache":
            config['enable_cache'] = bool(value)
        elif action == "set_cache_size":
            config['cache_size_mb'] = int(value)
        elif action == "enable_multicore":
            config['enable_multicore'] = bool(value)
        else:
            self.logger.warning(f"未知的动作类型: {action}")


class OptimizationStrategyManager:
    """优化策略管理器"""
    
    def __init__(self, 
                 config_dir: str = "config/optimization_strategies",
                 exception_handler: Optional[ExceptionHandler] = None):
        """初始化策略管理器
        
        Args:
            config_dir: 策略配置目录
            exception_handler: 异常处理器
        """
        self.config_dir = config_dir
        self.exception_handler = exception_handler
        self.logger = logging.getLogger(__name__)
        
        # 确保配置目录存在
        os.makedirs(config_dir, exist_ok=True)
        
        # 策略存储
        self._strategies: Dict[str, CustomOptimizationStrategy] = {}
        
        # 条件评估器
        self.evaluator = StrategyConditionEvaluator()
        
        # 加载策略
        self._load_strategies()
        
        # 创建默认模板策略
        self._create_default_templates()
        
        self.logger.info(f"策略管理器已初始化，加载了 {len(self._strategies)} 个策略")
    
    def _load_strategies(self) -> None:
        """加载策略配置"""
        try:
            for filename in os.listdir(self.config_dir):
                if filename.endswith('.json'):
                    filepath = os.path.join(self.config_dir, filename)
                    try:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                        
                        strategy = CustomOptimizationStrategy.from_dict(data)
                        self._strategies[strategy.name] = strategy
                        
                    except Exception as e:
                        self.logger.error(f"加载策略文件失败 [{filename}]: {str(e)}")
        
        except Exception as e:
            self.logger.error(f"加载策略配置失败: {str(e)}")
    
    def _create_default_templates(self) -> None:
        """创建默认模板策略"""
        # 高性能模板
        if "high_performance_template" not in self._strategies:
            high_perf_strategy = CustomOptimizationStrategy(
                name="high_performance_template",
                description="高性能优化模板，优先追求最高FPS",
                strategy_type=StrategyType.TEMPLATE,
                base_config={
                    'batch_size': 8,
                    'thread_count': 8,
                    'memory_limit_mb': 2048,
                    'enable_multicore': True,
                    'enable_cache': True,
                    'cache_size_mb': 1024
                },
                rules=[
                    StrategyRule(
                        name="低FPS增加批处理",
                        condition="fps < 20",
                        action="adjust_batch_size",
                        value=2,
                        priority=1,
                        description="当FPS低于20时，增加批处理大小"
                    ),
                    StrategyRule(
                        name="高CPU使用率减少线程",
                        condition="cpu_usage > 90",
                        action="adjust_thread_count",
                        value=-2,
                        priority=2,
                        description="当CPU使用率超过90%时，减少线程数"
                    )
                ]
            )
            self._strategies["high_performance_template"] = high_perf_strategy
        
        # 平衡模板
        if "balanced_template" not in self._strategies:
            balanced_strategy = CustomOptimizationStrategy(
                name="balanced_template",
                description="平衡优化模板，兼顾性能和资源使用",
                strategy_type=StrategyType.TEMPLATE,
                base_config={
                    'batch_size': 4,
                    'thread_count': 4,
                    'memory_limit_mb': 1024,
                    'enable_multicore': True,
                    'enable_cache': True,
                    'cache_size_mb': 512
                },
                rules=[
                    StrategyRule(
                        name="性能下降调整",
                        condition="fps_ratio < 0.8",
                        action="adjust_batch_size",
                        value=1,
                        priority=1,
                        description="当FPS比基线低20%时，增加批处理大小"
                    ),
                    StrategyRule(
                        name="内存使用过高",
                        condition="memory_usage_mb > 1500",
                        action="adjust_memory_limit",
                        value=-256,
                        priority=2,
                        description="当内存使用超过1.5GB时，减少内存限制"
                    )
                ]
            )
            self._strategies["balanced_template"] = balanced_strategy
        
        # 节能模板
        if "power_save_template" not in self._strategies:
            power_save_strategy = CustomOptimizationStrategy(
                name="power_save_template",
                description="节能优化模板，最小化资源使用",
                strategy_type=StrategyType.TEMPLATE,
                base_config={
                    'batch_size': 2,
                    'thread_count': 2,
                    'memory_limit_mb': 512,
                    'enable_multicore': False,
                    'enable_cache': True,
                    'cache_size_mb': 256
                },
                rules=[
                    StrategyRule(
                        name="CPU使用率控制",
                        condition="cpu_usage > 50",
                        action="adjust_thread_count",
                        value=-1,
                        priority=1,
                        description="当CPU使用率超过50%时，减少线程数"
                    )
                ]
            )
            self._strategies["power_save_template"] = power_save_strategy
    
    def create_strategy(self, strategy: CustomOptimizationStrategy) -> bool:
        """创建新策略
        
        Args:
            strategy: 策略对象
            
        Returns:
            是否成功创建
        """
        try:
            # 验证策略
            if not self._validate_strategy(strategy):
                return False
            
            # 设置创建时间
            strategy.created_time = time.time()
            strategy.modified_time = time.time()
            
            # 保存到内存
            self._strategies[strategy.name] = strategy
            
            # 保存到文件
            self._save_strategy(strategy)
            
            self.logger.info(f"策略已创建: {strategy.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"创建策略失败: {str(e)}")
            if self.exception_handler:
                self.exception_handler.handle_exception(e, "OptimizationStrategyManager.create_strategy")
            return False
    
    def update_strategy(self, strategy: CustomOptimizationStrategy) -> bool:
        """更新策略
        
        Args:
            strategy: 策略对象
            
        Returns:
            是否成功更新
        """
        try:
            if strategy.name not in self._strategies:
                self.logger.error(f"策略不存在: {strategy.name}")
                return False
            
            # 验证策略
            if not self._validate_strategy(strategy):
                return False
            
            # 更新修改时间
            strategy.modified_time = time.time()
            
            # 保存到内存
            self._strategies[strategy.name] = strategy
            
            # 保存到文件
            self._save_strategy(strategy)
            
            self.logger.info(f"策略已更新: {strategy.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"更新策略失败: {str(e)}")
            if self.exception_handler:
                self.exception_handler.handle_exception(e, "OptimizationStrategyManager.update_strategy")
            return False
    
    def delete_strategy(self, strategy_name: str) -> bool:
        """删除策略
        
        Args:
            strategy_name: 策略名称
            
        Returns:
            是否成功删除
        """
        try:
            if strategy_name not in self._strategies:
                self.logger.error(f"策略不存在: {strategy_name}")
                return False
            
            strategy = self._strategies[strategy_name]
            
            # 不允许删除模板策略
            if strategy.strategy_type == StrategyType.TEMPLATE:
                self.logger.error(f"不能删除模板策略: {strategy_name}")
                return False
            
            # 从内存中删除
            del self._strategies[strategy_name]
            
            # 删除文件
            filepath = os.path.join(self.config_dir, f"{strategy_name}.json")
            if os.path.exists(filepath):
                os.remove(filepath)
            
            self.logger.info(f"策略已删除: {strategy_name}")
            return True
            
        except Exception as e:
            self.logger.error(f"删除策略失败: {str(e)}")
            if self.exception_handler:
                self.exception_handler.handle_exception(e, "OptimizationStrategyManager.delete_strategy")
            return False
    
    def get_strategy(self, strategy_name: str) -> Optional[CustomOptimizationStrategy]:
        """获取策略
        
        Args:
            strategy_name: 策略名称
            
        Returns:
            策略对象，如果不存在返回None
        """
        return self._strategies.get(strategy_name)
    
    def list_strategies(self, strategy_type: Optional[StrategyType] = None) -> List[CustomOptimizationStrategy]:
        """列出策略
        
        Args:
            strategy_type: 策略类型过滤，None表示所有类型
            
        Returns:
            策略列表
        """
        strategies = list(self._strategies.values())
        
        if strategy_type:
            strategies = [s for s in strategies if s.strategy_type == strategy_type]
        
        return sorted(strategies, key=lambda s: s.created_time, reverse=True)
    
    def create_strategy_from_template(self, 
                                    template_name: str,
                                    new_name: str,
                                    description: str = "") -> Optional[CustomOptimizationStrategy]:
        """从模板创建策略
        
        Args:
            template_name: 模板名称
            new_name: 新策略名称
            description: 新策略描述
            
        Returns:
            创建的策略对象，失败返回None
        """
        try:
            template = self.get_strategy(template_name)
            if not template or template.strategy_type != StrategyType.TEMPLATE:
                self.logger.error(f"模板不存在或不是模板类型: {template_name}")
                return None
            
            # 复制模板
            new_strategy = CustomOptimizationStrategy(
                name=new_name,
                description=description or f"基于模板 {template_name} 创建",
                strategy_type=StrategyType.USER_DEFINED,
                rules=[
                    StrategyRule(
                        name=rule.name,
                        condition=rule.condition,
                        action=rule.action,
                        value=rule.value,
                        priority=rule.priority,
                        enabled=rule.enabled,
                        description=rule.description
                    )
                    for rule in template.rules
                ],
                base_config=template.base_config.copy(),
                author="user"
            )
            
            if self.create_strategy(new_strategy):
                return new_strategy
            
            return None
            
        except Exception as e:
            self.logger.error(f"从模板创建策略失败: {str(e)}")
            return None
    
    def get_strategy_implementation(self, strategy_name: str) -> Optional[OptimizationStrategy_Interface]:
        """获取策略实现
        
        Args:
            strategy_name: 策略名称
            
        Returns:
            策略实现对象
        """
        strategy = self.get_strategy(strategy_name)
        if not strategy:
            return None
        
        return UserDefinedStrategy(strategy, self.evaluator)
    
    def _validate_strategy(self, strategy: CustomOptimizationStrategy) -> bool:
        """验证策略配置
        
        Args:
            strategy: 策略对象
            
        Returns:
            是否有效
        """
        try:
            # 检查名称
            if not strategy.name or not strategy.name.strip():
                self.logger.error("策略名称不能为空")
                return False
            
            # 检查规则
            for rule in strategy.rules:
                if not rule.name or not rule.condition or not rule.action:
                    self.logger.error(f"规则配置不完整: {rule.name}")
                    return False
                
                # 验证条件表达式语法
                try:
                    compile(rule.condition, '<string>', 'eval')
                except SyntaxError as e:
                    self.logger.error(f"规则条件语法错误 [{rule.name}]: {str(e)}")
                    return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"策略验证失败: {str(e)}")
            return False
    
    def _save_strategy(self, strategy: CustomOptimizationStrategy) -> None:
        """保存策略到文件
        
        Args:
            strategy: 策略对象
        """
        filepath = os.path.join(self.config_dir, f"{strategy.name}.json")
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(strategy.to_dict(), f, indent=2, ensure_ascii=False)
    
    def export_strategy(self, strategy_name: str, filepath: str) -> bool:
        """导出策略到文件
        
        Args:
            strategy_name: 策略名称
            filepath: 导出文件路径
            
        Returns:
            是否成功导出
        """
        try:
            strategy = self.get_strategy(strategy_name)
            if not strategy:
                self.logger.error(f"策略不存在: {strategy_name}")
                return False
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(strategy.to_dict(), f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"策略已导出到: {filepath}")
            return True
            
        except Exception as e:
            self.logger.error(f"导出策略失败: {str(e)}")
            return False
    
    def import_strategy(self, filepath: str) -> bool:
        """从文件导入策略
        
        Args:
            filepath: 导入文件路径
            
        Returns:
            是否成功导入
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            strategy = CustomOptimizationStrategy.from_dict(data)
            
            # 检查是否已存在
            if strategy.name in self._strategies:
                self.logger.warning(f"策略已存在，将被覆盖: {strategy.name}")
            
            return self.create_strategy(strategy)
            
        except Exception as e:
            self.logger.error(f"导入策略失败: {str(e)}")
            return False