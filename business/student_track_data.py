# -*- coding: utf-8 -*-
"""
学生跟踪数据类模块

定义StudentTrackData类，用于存储和管理单个学生的完整跟踪信息和统计数据。
"""

from typing import Dict, List, Optional
from core.behavior_state import BehaviorState
from business.behavior_record import BehaviorRecord


class StudentTrackData:
    """
    学生跟踪数据类
    
    存储单个学生的完整跟踪信息，包括行为历史记录、时长统计、状态切换等。
    
    Attributes:
        track_id: 跟踪ID，唯一标识一个学生
        behavior_history: 行为记录历史列表
        first_seen_time: 首次出现时间（秒）
        last_seen_time: 最后出现时间（秒）
        total_duration: 总跟踪时长（秒）
        state_durations: 各状态时长字典 {BehaviorState: float}
        state_counts: 各状态出现次数字典 {BehaviorState: int}
        switch_count: 状态切换次数
    """
    
    def __init__(self, track_id: int):
        """
        初始化学生跟踪数据
        
        Args:
            track_id: 跟踪ID
        """
        self.track_id = track_id
        self.behavior_history: List[BehaviorRecord] = []
        self.first_seen_time = 0.0
        self.last_seen_time = 0.0
        self.total_duration = 0.0
        self.state_durations: Dict[BehaviorState, float] = {}
        self.state_counts: Dict[BehaviorState, int] = {}
        self.switch_count = 0
        self._last_state: Optional[BehaviorState] = None
        
        # 初始化所有状态的统计数据为0
        for state in BehaviorState.get_all_states():
            self.state_durations[state] = 0.0
            self.state_counts[state] = 0
    
    def add_record(self, record: BehaviorRecord):
        """
        添加行为记录
        
        更新行为历史、时间统计、状态计数和切换次数。
        
        Args:
            record: 行为记录对象
        """
        # 添加到历史记录
        self.behavior_history.append(record)
        
        # 更新时间信息
        if not self.behavior_history or len(self.behavior_history) == 1:
            self.first_seen_time = record.timestamp
        self.last_seen_time = record.timestamp
        
        # 更新状态计数
        self.state_counts[record.behavior_state] = self.state_counts.get(record.behavior_state, 0) + 1
        
        # 检测状态切换
        if self._last_state is not None and self._last_state != record.behavior_state:
            self.switch_count += 1
        
        self._last_state = record.behavior_state
    
    def calculate_statistics(self):
        """
        计算统计数据
        
        根据行为历史记录计算各状态的时长和总时长。
        假设相邻记录之间的时间间隔为该状态的持续时长。
        """
        if len(self.behavior_history) < 2:
            # 如果只有一条或没有记录，无法计算时长
            self.total_duration = 0.0
            return
        
        # 重置状态时长
        for state in BehaviorState.get_all_states():
            self.state_durations[state] = 0.0
        
        # 计算每个状态的时长
        for i in range(len(self.behavior_history) - 1):
            current_record = self.behavior_history[i]
            next_record = self.behavior_history[i + 1]
            
            # 计算时间间隔
            duration = next_record.timestamp - current_record.timestamp
            
            # 累加到对应状态的时长
            self.state_durations[current_record.behavior_state] += duration
        
        # 计算总时长
        self.total_duration = self.last_seen_time - self.first_seen_time
    
    def get_attention_ratio(self) -> float:
        """
        获取专注率
        
        专注率 = (专注时长 + 举手时长) / 总时长
        
        Returns:
            专注率，范围0.0-1.0，如果总时长为0则返回0.0
        """
        if self.total_duration <= 0:
            return 0.0
        
        # 计算专注相关状态的总时长
        attention_duration = 0.0
        for state in BehaviorState.get_all_states():
            if BehaviorState.is_attention_state(state):
                attention_duration += self.state_durations.get(state, 0.0)
        
        return attention_duration / self.total_duration
    
    def get_state_percentage(self, state: BehaviorState) -> float:
        """
        获取指定状态的时长占比
        
        Args:
            state: 行为状态
            
        Returns:
            状态时长占比，范围0.0-1.0
        """
        if self.total_duration <= 0:
            return 0.0
        
        return self.state_durations.get(state, 0.0) / self.total_duration
    
    def to_dict(self) -> dict:
        """
        转换为字典格式
        
        Returns:
            包含所有统计数据的字典
        """
        return {
            'track_id': self.track_id,
            'first_seen_time': self.first_seen_time,
            'last_seen_time': self.last_seen_time,
            'total_duration': self.total_duration,
            'state_durations': {
                BehaviorState.get_name(state): duration 
                for state, duration in self.state_durations.items()
            },
            'state_counts': {
                BehaviorState.get_name(state): count 
                for state, count in self.state_counts.items()
            },
            'switch_count': self.switch_count,
            'attention_ratio': self.get_attention_ratio(),
            'record_count': len(self.behavior_history)
        }
