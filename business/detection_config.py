# -*- coding: utf-8 -*-
"""
检测配置管理模块

提供行为变化检测的配置管理功能。
"""

import os
import json
from typing import Dict, Any, Optional
from utils.log_manager import LogManager


# 默认检测配置
DEFAULT_DETECTION_CONFIG = {
    # 检测间隔
    'detection_interval': 60,  # 秒
    'min_interval': 30,
    'max_interval': 300,
    
    # 时间窗口
    'analysis_window': 120,  # 分析窗口（秒）
    
    # 注意力下降阈值
    'attention_decline_threshold': 0.3,  # 30%
    'attention_decline_duration': 2,  # 持续检测周期数
    
    # 状态切换阈值
    'normal_switch_frequency': 2.5,  # 次/分钟
    'switch_threshold_multiplier': 2.0,
    
    # 异常持续时长阈值
    'abnormal_duration_threshold': 300,  # 5分钟
    
    # 稳定状态阈值
    'stable_max_switch_frequency': 1.0,
    'stable_attention_change_threshold': 0.05,
    
    # 告警配置
    'enable_alerts': True,
    'alert_cooldown': 60,  # 告警冷却时间（秒）
}


class DetectionConfigError(Exception):
    """检测配置错误"""
    pass


def validate_detection_config(config: Dict[str, Any]) -> bool:
    """
    验证检测配置
    
    Args:
        config: 配置字典
    
    Returns:
        验证是否通过
    
    Raises:
        DetectionConfigError: 配置无效时抛出
    """
    # 验证检测间隔
    interval = config.get('detection_interval', 60)
    min_interval = config.get('min_interval', 30)
    max_interval = config.get('max_interval', 300)
    
    if not isinstance(interval, (int, float)) or interval <= 0:
        raise DetectionConfigError(f"检测间隔必须是正数，当前值: {interval}")
    
    if not (min_interval <= interval <= max_interval):
        raise DetectionConfigError(
            f"检测间隔必须在 {min_interval}-{max_interval} 秒之间，当前值: {interval}"
        )
    
    # 验证分析窗口
    analysis_window = config.get('analysis_window', 120)
    if not isinstance(analysis_window, (int, float)) or analysis_window <= 0:
        raise DetectionConfigError(f"分析窗口必须是正数，当前值: {analysis_window}")
    
    if analysis_window < interval:
        raise DetectionConfigError(
            f"分析窗口 ({analysis_window}秒) 不能小于检测间隔 ({interval}秒)"
        )
    
    # 验证注意力下降阈值
    attention_threshold = config.get('attention_decline_threshold', 0.3)
    if not isinstance(attention_threshold, (int, float)) or not (0 < attention_threshold <= 1):
        raise DetectionConfigError(
            f"注意力下降阈值必须在0-1之间，当前值: {attention_threshold}"
        )
    
    # 验证状态切换频率
    switch_freq = config.get('normal_switch_frequency', 2.5)
    if not isinstance(switch_freq, (int, float)) or switch_freq < 0:
        raise DetectionConfigError(
            f"正常切换频率必须是非负数，当前值: {switch_freq}"
        )
    
    # 验证异常持续时长阈值
    abnormal_threshold = config.get('abnormal_duration_threshold', 300)
    if not isinstance(abnormal_threshold, (int, float)) or abnormal_threshold <= 0:
        raise DetectionConfigError(
            f"异常持续时长阈值必须是正数，当前值: {abnormal_threshold}"
        )
    
    return True


def load_detection_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """
    加载检测配置
    
    Args:
        config_path: 配置文件路径，None表示使用默认配置
    
    Returns:
        配置字典
    
    Raises:
        DetectionConfigError: 配置加载或验证失败时抛出
    """
    logger = LogManager.setup_logger('DetectionConfig', 'logs/app.log')
    
    # 如果没有指定路径或文件不存在，使用默认配置
    if config_path is None or not os.path.exists(config_path):
        if config_path is not None:
            logger.warning(f"配置文件不存在: {config_path}，使用默认配置")
        config = DEFAULT_DETECTION_CONFIG.copy()
    else:
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            logger.info(f"成功加载配置文件: {config_path}")
            
            # 合并默认配置（确保所有必需的键都存在）
            merged_config = DEFAULT_DETECTION_CONFIG.copy()
            merged_config.update(config)
            config = merged_config
            
        except json.JSONDecodeError as e:
            raise DetectionConfigError(f"配置文件格式错误: {str(e)}")
        except Exception as e:
            raise DetectionConfigError(f"加载配置文件失败: {str(e)}")
    
    # 验证配置
    try:
        validate_detection_config(config)
    except DetectionConfigError as e:
        logger.error(f"配置验证失败: {str(e)}")
        raise
    
    return config


def save_detection_config(config: Dict[str, Any], config_path: str) -> bool:
    """
    保存检测配置
    
    Args:
        config: 配置字典
        config_path: 配置文件路径
    
    Returns:
        保存是否成功
    
    Raises:
        DetectionConfigError: 配置验证或保存失败时抛出
    """
    logger = LogManager.setup_logger('DetectionConfig', 'logs/app.log')
    
    # 验证配置
    try:
        validate_detection_config(config)
    except DetectionConfigError as e:
        logger.error(f"配置验证失败: {str(e)}")
        raise
    
    try:
        # 确保目录存在
        config_dir = os.path.dirname(config_path)
        if config_dir and not os.path.exists(config_dir):
            os.makedirs(config_dir, exist_ok=True)
        
        # 保存配置
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        
        logger.info(f"成功保存配置文件: {config_path}")
        return True
        
    except Exception as e:
        error_msg = f"保存配置文件失败: {str(e)}"
        logger.error(error_msg)
        raise DetectionConfigError(error_msg)


def get_default_config() -> Dict[str, Any]:
    """
    获取默认配置
    
    Returns:
        默认配置字典的副本
    """
    return DEFAULT_DETECTION_CONFIG.copy()


def merge_configs(base_config: Dict[str, Any], 
                 override_config: Dict[str, Any]) -> Dict[str, Any]:
    """
    合并配置
    
    Args:
        base_config: 基础配置
        override_config: 覆盖配置
    
    Returns:
        合并后的配置
    """
    merged = base_config.copy()
    merged.update(override_config)
    return merged


def get_config_summary(config: Dict[str, Any]) -> str:
    """
    获取配置摘要
    
    Args:
        config: 配置字典
    
    Returns:
        配置摘要字符串
    """
    summary_lines = [
        "行为变化检测配置摘要:",
        f"  检测间隔: {config.get('detection_interval', 60)}秒",
        f"  分析窗口: {config.get('analysis_window', 120)}秒",
        f"  注意力下降阈值: {config.get('attention_decline_threshold', 0.3):.1%}",
        f"  正常切换频率: {config.get('normal_switch_frequency', 2.5):.1f}次/分钟",
        f"  异常持续时长阈值: {config.get('abnormal_duration_threshold', 300)}秒",
        f"  告警功能: {'启用' if config.get('enable_alerts', True) else '禁用'}"
    ]
    return "\n".join(summary_lines)


def update_config_value(config: Dict[str, Any], key: str, value: Any) -> Dict[str, Any]:
    """
    更新配置值
    
    Args:
        config: 配置字典
        key: 配置键
        value: 新值
    
    Returns:
        更新后的配置
    
    Raises:
        DetectionConfigError: 更新后的配置验证失败时抛出
    """
    updated_config = config.copy()
    updated_config[key] = value
    
    # 验证更新后的配置
    validate_detection_config(updated_config)
    
    return updated_config
