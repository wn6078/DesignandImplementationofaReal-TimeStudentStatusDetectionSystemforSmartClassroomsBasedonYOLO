# -*- coding: utf-8 -*-
"""
行为指标计算模块

提供学生行为变化指标的计算函数。
"""

from typing import List, Dict, Tuple, Optional
from business.student_track_data import StudentTrackData
from business.behavior_record import BehaviorRecord
from business.behavior_change_types import BehaviorMetrics
from core.behavior_state import BehaviorState


def get_records_in_window(student_data: StudentTrackData, time_window: float, 
                          end_time: Optional[float] = None) -> List[BehaviorRecord]:
    """
    获取时间窗口内的行为记录
    
    Args:
        student_data: 学生跟踪数据
        time_window: 时间窗口（秒）
        end_time: 窗口结束时间，None表示使用最后记录时间
    
    Returns:
        时间窗口内的行为记录列表
    """
    if not student_data.behavior_history:
        return []
    
    if end_time is None:
        end_time = student_data.last_seen_time
    
    start_time = end_time - time_window
    
    return [
        record for record in student_data.behavior_history
        if start_time <= record.timestamp <= end_time
    ]


def count_state_switches(records: List[BehaviorRecord]) -> int:
    """
    计算状态切换次数
    
    Args:
        records: 行为记录列表
    
    Returns:
        状态切换次数
    """
    if len(records) < 2:
        return 0
    
    switch_count = 0
    for i in range(len(records) - 1):
        if records[i].behavior_state != records[i + 1].behavior_state:
            switch_count += 1
    
    return switch_count


def calculate_switch_frequency(student_data: StudentTrackData, time_window: float) -> Tuple[float, int]:
    """
    计算状态切换频率
    
    Args:
        student_data: 学生跟踪数据
        time_window: 时间窗口（秒）
    
    Returns:
        (切换频率（次/分钟）, 切换次数)
    """
    recent_records = get_records_in_window(student_data, time_window)
    
    if not recent_records:
        return 0.0, 0
    
    switch_count = count_state_switches(recent_records)
    
    # 计算实际时间跨度
    if len(recent_records) >= 2:
        actual_duration = recent_records[-1].timestamp - recent_records[0].timestamp
        if actual_duration > 0:
            frequency = (switch_count / actual_duration) * 60
            return frequency, switch_count
    
    return 0.0, switch_count


def calculate_attention_trend(current_ratio: float, previous_ratio: float, 
                             threshold: float = 0.05) -> Tuple[str, float]:
    """
    计算专注度趋势
    
    Args:
        current_ratio: 当前专注率
        previous_ratio: 之前专注率
        threshold: 变化阈值（默认5%）
    
    Returns:
        (趋势字符串 ('up', 'down', 'stable'), 变化量)
    """
    change = current_ratio - previous_ratio
    
    if abs(change) < threshold:
        return 'stable', change
    
    return ('up' if change > 0 else 'down'), change


def calculate_state_durations(records: List[BehaviorRecord]) -> Dict[BehaviorState, float]:
    """
    计算各状态的持续时长
    
    Args:
        records: 行为记录列表
    
    Returns:
        状态到持续时长的字典
    """
    durations: Dict[BehaviorState, float] = {}
    
    if len(records) < 2:
        return durations
    
    for i in range(len(records) - 1):
        current_record = records[i]
        next_record = records[i + 1]
        duration = next_record.timestamp - current_record.timestamp
        
        if current_record.behavior_state not in durations:
            durations[current_record.behavior_state] = 0.0
        durations[current_record.behavior_state] += duration
    
    return durations


def identify_dominant_state(student_data: StudentTrackData, time_window: float) -> Optional[BehaviorState]:
    """
    识别主导行为状态
    
    Args:
        student_data: 学生跟踪数据
        time_window: 时间窗口（秒）
    
    Returns:
        主导状态（持续时间最长的状态）
    """
    recent_records = get_records_in_window(student_data, time_window)
    
    if not recent_records:
        return None
    
    state_durations = calculate_state_durations(recent_records)
    
    if not state_durations:
        # 如果只有一条记录，返回该记录的状态
        return recent_records[0].behavior_state if recent_records else None
    
    return max(state_durations, key=state_durations.get)


def calculate_abnormal_duration(student_data: StudentTrackData, time_window: float) -> Tuple[float, float]:
    """
    计算非专注状态持续时长
    
    Args:
        student_data: 学生跟踪数据
        time_window: 时间窗口（秒）
    
    Returns:
        (非专注状态持续时长（秒）, 非专注状态占比)
    """
    recent_records = get_records_in_window(student_data, time_window)
    
    if not recent_records:
        return 0.0, 0.0
    
    state_durations = calculate_state_durations(recent_records)
    
    # 计算非专注状态的总时长
    abnormal_duration = 0.0
    for state, duration in state_durations.items():
        if not BehaviorState.is_attention_state(state):
            abnormal_duration += duration
    
    # 计算总时长
    total_duration = sum(state_durations.values())
    
    # 计算占比
    abnormal_ratio = abnormal_duration / total_duration if total_duration > 0 else 0.0
    
    return abnormal_duration, abnormal_ratio


def calculate_attention_ratio(student_data: StudentTrackData, time_window: float) -> float:
    """
    计算时间窗口内的专注率
    
    Args:
        student_data: 学生跟踪数据
        time_window: 时间窗口（秒）
    
    Returns:
        专注率（0.0-1.0）
    """
    recent_records = get_records_in_window(student_data, time_window)
    
    if not recent_records:
        return 0.0
    
    state_durations = calculate_state_durations(recent_records)
    
    # 计算专注状态的总时长
    attention_duration = 0.0
    for state, duration in state_durations.items():
        if BehaviorState.is_attention_state(state):
            attention_duration += duration
    
    # 计算总时长
    total_duration = sum(state_durations.values())
    
    return attention_duration / total_duration if total_duration > 0 else 0.0


def calculate_behavior_metrics(student_data: StudentTrackData, 
                               time_window: float,
                               previous_metrics: Optional[BehaviorMetrics] = None) -> BehaviorMetrics:
    """
    计算学生行为变化指标
    
    Args:
        student_data: 学生跟踪数据
        time_window: 分析时间窗口（秒）
        previous_metrics: 之前的指标（用于计算变化）
    
    Returns:
        BehaviorMetrics实例
    """
    metrics = BehaviorMetrics()
    
    # 计算状态切换频率
    switch_freq, switch_count = calculate_switch_frequency(student_data, time_window)
    metrics.switch_frequency = switch_freq
    metrics.switch_count = switch_count
    
    # 计算当前专注率
    metrics.attention_ratio = calculate_attention_ratio(student_data, time_window)
    
    # 计算专注度趋势
    if previous_metrics is not None:
        trend, change = calculate_attention_trend(
            metrics.attention_ratio,
            previous_metrics.attention_ratio
        )
        metrics.attention_trend = trend
        metrics.attention_change = change
    else:
        metrics.attention_trend = 'stable'
        metrics.attention_change = 0.0
    
    # 识别主导状态
    metrics.dominant_state = identify_dominant_state(student_data, time_window)
    
    # 检查主导状态是否变化
    if previous_metrics is not None and previous_metrics.dominant_state is not None:
        metrics.previous_dominant_state = previous_metrics.dominant_state
        metrics.dominant_state_changed = (
            metrics.dominant_state != previous_metrics.dominant_state
        )
    else:
        metrics.previous_dominant_state = None
        metrics.dominant_state_changed = False
    
    # 计算异常行为持续时长
    abnormal_duration, abnormal_ratio = calculate_abnormal_duration(student_data, time_window)
    metrics.abnormal_duration = abnormal_duration
    metrics.abnormal_ratio = abnormal_ratio
    
    return metrics
