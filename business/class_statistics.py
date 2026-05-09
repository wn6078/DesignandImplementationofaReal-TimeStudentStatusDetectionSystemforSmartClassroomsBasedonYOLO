# -*- coding: utf-8 -*-
"""
班级统计类模块

定义ClassStatistics类，用于存储和管理班级整体的统计信息。
"""

from typing import Dict, List, Tuple
from core.behavior_state import BehaviorState
from core.track_result import TrackResult


class ClassStatistics:
    """
    班级整体统计类
    
    存储班级层面的统计信息，包括学生总数、当前状态分布、专注率历史等。
    
    Attributes:
        total_students: 学生总数（当前活跃的跟踪目标数量）
        current_state_counts: 当前各状态学生数量字典 {BehaviorState: int}
        attention_rate_history: 专注率历史记录列表 [(timestamp, attention_rate)]
        state_distribution: 整体状态分布字典 {BehaviorState: float}（累计占比）
    """
    
    def __init__(self):
        """初始化班级统计"""
        self.total_students = 0
        self.current_state_counts: Dict[BehaviorState, int] = {}
        self.attention_rate_history: List[Tuple[float, float]] = []
        self.state_distribution: Dict[BehaviorState, float] = {}
        
        # 初始化所有状态的计数为0
        for state in BehaviorState.get_all_states():
            self.current_state_counts[state] = 0
            self.state_distribution[state] = 0.0
        
        # 用于累计计算状态分布
        self._total_observations = 0
        self._cumulative_state_counts: Dict[BehaviorState, int] = {}
        for state in BehaviorState.get_all_states():
            self._cumulative_state_counts[state] = 0
    
    def update(self, tracks: List[TrackResult], timestamp: float):
        """
        更新统计数据
        
        根据当前帧的跟踪结果更新班级统计信息。
        
        Args:
            tracks: 当前帧的跟踪结果列表
            timestamp: 当前时间戳（秒）
        """
        # 更新学生总数
        self.total_students = len(tracks)
        
        # 重置当前状态计数
        for state in BehaviorState.get_all_states():
            self.current_state_counts[state] = 0
        
        # 统计当前各状态的学生数量
        for track in tracks:
            self.current_state_counts[track.behavior_state] += 1
            self._cumulative_state_counts[track.behavior_state] += 1
        
        # 更新总观测次数
        self._total_observations += len(tracks)
        
        # 计算累计状态分布
        if self._total_observations > 0:
            for state in BehaviorState.get_all_states():
                self.state_distribution[state] = (
                    self._cumulative_state_counts[state] / self._total_observations
                )
        
        # 计算并记录当前专注率
        current_attention_rate = self.get_current_attention_rate()
        self.attention_rate_history.append((timestamp, current_attention_rate))
    
    def get_current_attention_rate(self) -> float:
        """
        获取当前专注率
        
        专注率 = (专注学生数 + 举手学生数) / 学生总数
        
        Returns:
            当前专注率，范围0.0-1.0，如果学生总数为0则返回0.0
        """
        if self.total_students == 0:
            return 0.0
        
        # 计算专注相关状态的学生数
        attention_count = 0
        for state in BehaviorState.get_all_states():
            if BehaviorState.is_attention_state(state):
                attention_count += self.current_state_counts.get(state, 0)
        
        return attention_count / self.total_students
    
    def get_average_attention_rate(self) -> float:
        """
        获取平均专注率
        
        Returns:
            历史平均专注率，范围0.0-1.0
        """
        if not self.attention_rate_history:
            return 0.0
        
        total_rate = sum(rate for _, rate in self.attention_rate_history)
        return total_rate / len(self.attention_rate_history)
    
    def get_state_distribution_percentage(self) -> Dict[str, float]:
        """
        获取状态分布百分比（用于显示）
        
        Returns:
            状态名称到百分比的字典
        """
        return {
            BehaviorState.get_name(state): percentage * 100
            for state, percentage in self.state_distribution.items()
        }
    
    def to_dict(self) -> dict:
        """
        转换为字典格式
        
        Returns:
            包含所有统计数据的字典
        """
        return {
            'total_students': self.total_students,
            'current_state_counts': {
                BehaviorState.get_name(state): count
                for state, count in self.current_state_counts.items()
            },
            'current_attention_rate': self.get_current_attention_rate(),
            'average_attention_rate': self.get_average_attention_rate(),
            'state_distribution': {
                BehaviorState.get_name(state): percentage
                for state, percentage in self.state_distribution.items()
            },
            'attention_rate_history_length': len(self.attention_rate_history)
        }
    
    def reset(self):
        """重置统计数据"""
        self.total_students = 0
        self.attention_rate_history.clear()
        self._total_observations = 0
        
        for state in BehaviorState.get_all_states():
            self.current_state_counts[state] = 0
            self.state_distribution[state] = 0.0
            self._cumulative_state_counts[state] = 0
