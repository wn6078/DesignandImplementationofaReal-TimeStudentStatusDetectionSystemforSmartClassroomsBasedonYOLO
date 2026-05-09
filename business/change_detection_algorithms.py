# -*- coding: utf-8 -*-
"""
变化识别算法模块

实现各种行为变化类型的识别算法。
"""

from typing import Tuple, Dict, Any, Optional, List
from business.behavior_change_types import BehaviorMetrics, ChangeType
from core.behavior_state import BehaviorState


def detect_attention_decline(metrics: BehaviorMetrics, config: Dict[str, Any]) -> Tuple[bool, float]:
    """
    检测注意力下降
    
    条件：
    1. 专注率下降超过阈值（默认30%）
    2. 趋势为下降
    
    Args:
        metrics: BehaviorMetrics实例
        config: 配置参数
    
    Returns:
        (是否检测到, 严重程度)
    """
    threshold = config.get('attention_decline_threshold', 0.3)
    
    if (metrics.attention_trend == 'down' and 
        abs(metrics.attention_change) >= threshold):
        severity = min(abs(metrics.attention_change) / threshold, 1.0)
        return True, severity
    
    return False, 0.0


def detect_attention_recovery(metrics: BehaviorMetrics, config: Dict[str, Any]) -> Tuple[bool, float]:
    """
    检测注意力恢复
    
    条件：
    1. 专注率上升
    2. 从非专注状态恢复到专注状态
    
    Args:
        metrics: BehaviorMetrics实例
        config: 配置参数
    
    Returns:
        (是否检测到, 严重程度)
    """
    if (metrics.attention_trend == 'up' and 
        metrics.dominant_state_changed and
        metrics.dominant_state is not None and
        BehaviorState.is_attention_state(metrics.dominant_state)):
        severity = min(abs(metrics.attention_change) / 0.3, 1.0)
        return True, severity
    
    return False, 0.0


def detect_frequent_switching(metrics: BehaviorMetrics, config: Dict[str, Any]) -> Tuple[bool, float]:
    """
    检测频繁状态切换
    
    条件：
    状态切换频率超过正常值的2倍（默认阈值：5次/分钟）
    
    Args:
        metrics: BehaviorMetrics实例
        config: 配置参数
    
    Returns:
        (是否检测到, 严重程度)
    """
    normal_frequency = config.get('normal_switch_frequency', 2.5)
    threshold_multiplier = config.get('switch_threshold_multiplier', 2.0)
    threshold = normal_frequency * threshold_multiplier
    
    if metrics.switch_frequency > threshold:
        severity = min(metrics.switch_frequency / threshold, 1.0)
        return True, severity
    
    return False, 0.0


def detect_persistent_abnormal(metrics: BehaviorMetrics, config: Dict[str, Any]) -> Tuple[bool, float]:
    """
    检测持续异常行为
    
    条件：
    非专注状态持续时间超过阈值（默认5分钟）
    
    Args:
        metrics: BehaviorMetrics实例
        config: 配置参数
    
    Returns:
        (是否检测到, 严重程度)
    """
    threshold = config.get('abnormal_duration_threshold', 300)  # 5分钟
    
    if metrics.abnormal_duration > threshold:
        severity = min(metrics.abnormal_duration / threshold, 1.0)
        return True, severity
    
    return False, 0.0


def detect_state_stable(metrics: BehaviorMetrics, config: Dict[str, Any]) -> Tuple[bool, float]:
    """
    检测状态稳定
    
    条件：
    1. 专注度趋势稳定
    2. 状态切换频率低
    3. 主导状态未变化
    
    Args:
        metrics: BehaviorMetrics实例
        config: 配置参数
    
    Returns:
        (是否检测到, 严重程度)
    """
    max_switch_frequency = config.get('stable_max_switch_frequency', 1.0)
    
    if (metrics.attention_trend == 'stable' and 
        metrics.switch_frequency < max_switch_frequency and
        not metrics.dominant_state_changed):
        return True, 0.0  # 稳定状态不需要严重程度
    
    return False, 0.0


def identify_change_type(metrics: BehaviorMetrics, config: Dict[str, Any]) -> Optional[Tuple[ChangeType, float]]:
    """
    识别行为变化类型
    
    按优先级检测各种变化类型，返回第一个匹配的类型。
    
    优先级顺序：
    1. 注意力下降（最重要）
    2. 持续异常
    3. 频繁切换
    4. 注意力恢复
    5. 状态稳定
    
    Args:
        metrics: BehaviorMetrics实例
        config: 配置参数
    
    Returns:
        (变化类型, 严重程度) 或 None（如果没有检测到变化）
    """
    # 按优先级检测
    detection_functions = [
        (ChangeType.ATTENTION_DECLINE, detect_attention_decline),
        (ChangeType.PERSISTENT_ABNORMAL, detect_persistent_abnormal),
        (ChangeType.FREQUENT_SWITCHING, detect_frequent_switching),
        (ChangeType.ATTENTION_RECOVERY, detect_attention_recovery),
        (ChangeType.STATE_STABLE, detect_state_stable),
    ]
    
    for change_type, detect_func in detection_functions:
        detected, severity = detect_func(metrics, config)
        if detected:
            return change_type, severity
    
    return None


def generate_change_description(change_type: ChangeType, metrics: BehaviorMetrics, 
                                track_id: int) -> str:
    """
    生成行为变化描述
    
    Args:
        change_type: 变化类型
        metrics: 行为指标
        track_id: 学生跟踪ID
    
    Returns:
        变化描述字符串
    """
    descriptions = {
        ChangeType.ATTENTION_DECLINE: (
            f"学生{track_id}注意力下降，专注率从{metrics.attention_ratio - metrics.attention_change:.1%}"
            f"降至{metrics.attention_ratio:.1%}"
        ),
        ChangeType.ATTENTION_RECOVERY: (
            f"学生{track_id}注意力恢复，专注率从{metrics.attention_ratio - metrics.attention_change:.1%}"
            f"升至{metrics.attention_ratio:.1%}"
        ),
        ChangeType.FREQUENT_SWITCHING: (
            f"学生{track_id}频繁切换状态，切换频率{metrics.switch_frequency:.1f}次/分钟"
        ),
        ChangeType.PERSISTENT_ABNORMAL: (
            f"学生{track_id}持续异常行为，非专注状态已持续{metrics.abnormal_duration:.0f}秒"
        ),
        ChangeType.STATE_STABLE: (
            f"学生{track_id}状态稳定，当前专注率{metrics.attention_ratio:.1%}"
        )
    }
    
    return descriptions.get(change_type, f"学生{track_id}行为变化")


def get_all_change_types() -> List[ChangeType]:
    """
    获取所有变化类型
    
    Returns:
        变化类型列表
    """
    return list(ChangeType)


def get_change_type_priority(change_type: ChangeType) -> int:
    """
    获取变化类型的优先级（数字越小优先级越高）
    
    Args:
        change_type: 变化类型
    
    Returns:
        优先级数字
    """
    priority_map = {
        ChangeType.ATTENTION_DECLINE: 1,
        ChangeType.PERSISTENT_ABNORMAL: 2,
        ChangeType.FREQUENT_SWITCHING: 3,
        ChangeType.ATTENTION_RECOVERY: 4,
        ChangeType.STATE_STABLE: 5
    }
    return priority_map.get(change_type, 99)
