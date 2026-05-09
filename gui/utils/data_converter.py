# -*- coding: utf-8 -*-
"""
数据格式转换工具模块

提供将业务层数据格式转换为GUI组件期望格式的工具函数。
包括：
- BehaviorState到GUI状态键的映射
- 统计数据格式转换
- 告警事件格式转换
- 跟踪数据到历史数据点的转换
"""

from datetime import datetime
from typing import Dict, List, Optional, Any

from core.behavior_state import BehaviorState
from core.track_result import TrackResult
from business.alert import AlertEvent


# BehaviorState枚举到GUI状态键的映射
STATE_KEY_MAPPING: Dict[BehaviorState, str] = {
    BehaviorState.HAND_UP: 'hand_up',
    BehaviorState.READING: 'reading',
    BehaviorState.WRITING: 'writing',
    BehaviorState.USING_DEVICE: 'phone',
    BehaviorState.HEAD_DOWN: 'head_down',
    BehaviorState.SLEEPING: 'sleeping'
}

# GUI状态键到BehaviorState枚举的反向映射
GUI_KEY_TO_STATE: Dict[str, BehaviorState] = {v: k for k, v in STATE_KEY_MAPPING.items()}


def convert_stats_to_gui_format(class_stats: dict, timestamp: Optional[float] = None) -> dict:
    """
    将AnalysisModule/ClassStatistics的统计格式转换为GUI组件格式
    
    Args:
        class_stats: 班级统计数据字典，格式为：
            {
                'total_students': int,
                'current_state_counts': {BehaviorState或状态名: int},
                'current_attention_rate': float,
                ...
            }
        timestamp: 可选的时间戳（秒），用于生成更新时间字符串
    
    Returns:
        GUI组件期望的格式：
        {
            'total_count': int,
            'update_time': str,  # 'HH:MM:SS'
            'states': {
                'focused': {'count': int, 'percent': float},
                'distracted': {'count': int, 'percent': float},
                'head_down': {'count': int, 'percent': float},
                'hand_raised': {'count': int, 'percent': float},
                'phone': {'count': int, 'percent': float},
                'sleeping': {'count': int, 'percent': float}
            }
        }
    """
    # 获取学生总数
    total_students = class_stats.get('total_students', 0)
    
    # 生成更新时间字符串
    if timestamp is not None:
        update_time = datetime.fromtimestamp(timestamp).strftime('%H:%M:%S')
    else:
        update_time = datetime.now().strftime('%H:%M:%S')
    
    # 获取当前状态计数
    current_state_counts = class_stats.get('current_state_counts', {})
    
    # 构建GUI格式的状态数据
    states = {}
    for state in BehaviorState.get_all_states():
        gui_key = STATE_KEY_MAPPING.get(state)
        if gui_key is None:
            continue
        
        # 尝试从不同格式的键获取计数
        count = 0
        if state in current_state_counts:
            # 键是BehaviorState枚举
            count = current_state_counts[state]
        elif BehaviorState.get_name(state) in current_state_counts:
            # 键是中文状态名
            count = current_state_counts[BehaviorState.get_name(state)]
        elif gui_key in current_state_counts:
            # 键是GUI状态键
            count = current_state_counts[gui_key]
        
        # 计算百分比
        percent = (count / total_students * 100) if total_students > 0 else 0.0
        
        states[gui_key] = {
            'count': count,
            'percent': percent
        }
    
    return {
        'total_count': total_students,
        'update_time': update_time,
        'states': states
    }


def convert_alert_to_gui_format(alert_event: AlertEvent) -> dict:
    """
    将AlertModule的告警事件转换为GUI格式
    
    Args:
        alert_event: AlertEvent对象
    
    Returns:
        GUI组件期望的告警格式：
        {
            'time': str,      # 'HH:MM:SS'
            'type': str,      # 告警类型/规则ID
            'message': str,   # 告警消息
            'level': str      # 'critical', 'warning', 'info'
        }
    """
    # 转换时间戳为时间字符串
    time_str = datetime.fromtimestamp(alert_event.timestamp).strftime('%H:%M:%S')
    
    # 映射严重级别到GUI级别
    severity_mapping = {
        'high': 'critical',
        'medium': 'warning',
        'low': 'info'
    }
    level = severity_mapping.get(alert_event.severity, 'info')
    
    return {
        'time': time_str,
        'type': alert_event.rule_id,
        'message': alert_event.message,
        'level': level
    }


def convert_tracks_to_history_point(
    tracks: List[TrackResult],
    timestamp: Optional[float] = None
) -> dict:
    """
    将跟踪结果列表转换为历史数据点（用于折线图）
    
    Args:
        tracks: TrackResult对象列表
        timestamp: 可选的时间戳（秒），用于生成时间字符串
    
    Returns:
        历史数据点格式：
        {
            'time': str,           # 'HH:MM'
            'timestamp': float,    # Unix时间戳（秒）
            'attention_rate': float, # 专注率（0-100）
            'focused': int,
            'distracted': int,
            'head_down': int,
            'hand_raised': int,
            'phone': int,
            'sleeping': int
        }
    """
    # 获取时间戳
    if timestamp is None:
        timestamp = datetime.now().timestamp()
    
    # 生成时间字符串
    time_str = datetime.fromtimestamp(timestamp).strftime('%H:%M')
    
    # 初始化各状态计数
    state_counts = {gui_key: 0 for gui_key in STATE_KEY_MAPPING.values()}
    
    # 统计各状态的学生数量
    attention_count = 0
    total_count = len(tracks)
    
    for track in tracks:
        gui_key = STATE_KEY_MAPPING.get(track.behavior_state)
        if gui_key is not None:
            state_counts[gui_key] += 1
        
        # 统计专注状态的学生数量
        if BehaviorState.is_attention_state(track.behavior_state):
            attention_count += 1
    
    # 计算专注率（百分比）
    attention_rate = (attention_count / total_count * 100) if total_count > 0 else 0.0
    
    # 构建历史数据点
    history_point = {
        'time': time_str,
        'timestamp': timestamp,
        'attention_rate': round(attention_rate, 1)
    }
    history_point.update(state_counts)
    
    return history_point


def convert_class_stats_dict_to_gui_format(stats_dict: dict, timestamp: Optional[float] = None) -> dict:
    """
    将ClassStatistics.to_dict()的输出转换为GUI格式
    
    这是一个便捷函数，专门处理ClassStatistics.to_dict()返回的格式，
    其中状态键是中文名称。
    
    Args:
        stats_dict: ClassStatistics.to_dict()的返回值
        timestamp: 可选的时间戳
    
    Returns:
        GUI组件期望的格式
    """
    # 中文状态名到GUI键的映射
    chinese_to_gui_key = {
        '举手': 'hand_up',
        '阅读': 'reading',
        '写作': 'writing',
        '使用手机': 'phone',
        '低头': 'head_down',
        '趴桌': 'sleeping'
    }
    
    total_students = stats_dict.get('total_students', 0)
    current_state_counts = stats_dict.get('current_state_counts', {})
    
    # 生成更新时间字符串
    if timestamp is not None:
        update_time = datetime.fromtimestamp(timestamp).strftime('%H:%M:%S')
    else:
        update_time = datetime.now().strftime('%H:%M:%S')
    
    # 构建GUI格式的状态数据
    states = {}
    for chinese_name, gui_key in chinese_to_gui_key.items():
        count = current_state_counts.get(chinese_name, 0)
        percent = (count / total_students * 100) if total_students > 0 else 0.0
        states[gui_key] = {
            'count': count,
            'percent': percent
        }
    
    return {
        'total_count': total_students,
        'update_time': update_time,
        'states': states
    }
