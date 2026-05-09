# -*- coding: utf-8 -*-
"""
分析统计模块

定义AnalysisModule类，负责记录行为时序数据并计算统计指标。
"""

from typing import Dict, List, Optional
from core.behavior_state import BehaviorState
from core.track_result import TrackResult
from business.behavior_record import BehaviorRecord
from business.student_track_data import StudentTrackData
from business.class_statistics import ClassStatistics


class AnalysisModule:
    """
    分析统计模块
    
    负责记录和分析学生行为数据，提供个体和班级统计信息。
    
    Attributes:
        student_tracks: 学生跟踪数据字典 {track_id: StudentTrackData}
        class_stats: 班级整体统计对象
        start_time: 分析开始时间（秒）
        current_time: 当前时间（秒）
        frame_interval: 帧间隔时间（秒），默认1/30
    """
    
    def __init__(self):
        """初始化分析模块"""
        self.student_tracks: Dict[int, StudentTrackData] = {}
        self.class_stats = ClassStatistics()
        self.start_time = 0.0
        self.current_time = 0.0
        self.frame_interval = 1.0 / 30  # 默认30fps
        self._frame_count = 0
    
    def update_tracking_data(self, tracks: List[TrackResult], timestamp: float):
        """
        更新跟踪数据
        
        记录每个学生的行为状态到历史记录，并更新班级统计。
        
        Args:
            tracks: 当前帧的跟踪结果列表
            timestamp: 当前时间戳（秒）
        """
        # 更新当前时间
        self.current_time = timestamp
        
        # 如果是第一次更新，设置开始时间
        if self._frame_count == 0:
            self.start_time = timestamp
        
        self._frame_count += 1
        
        # 为每个跟踪目标创建行为记录
        for track in tracks:
            # 如果是新的跟踪ID，创建StudentTrackData
            if track.track_id not in self.student_tracks:
                self.student_tracks[track.track_id] = StudentTrackData(track.track_id)
            
            # 创建行为记录
            record = BehaviorRecord(
                timestamp=timestamp,
                frame_id=self._frame_count,
                behavior_state=track.behavior_state,
                bbox=track.bbox,
                track_id=track.track_id,
                confidence=getattr(track, 'confidence', 0.0)
            )
            
            # 添加到学生跟踪数据
            self.student_tracks[track.track_id].add_record(record)
        
        # 更新所有学生的统计数据
        for student_data in self.student_tracks.values():
            student_data.calculate_statistics()
        
        # 更新班级统计
        self.class_stats.update(tracks, timestamp)
    
    def get_student_statistics(self, track_id: int) -> Optional[dict]:
        """
        获取单个学生的统计数据
        
        Args:
            track_id: 学生跟踪ID
            
        Returns:
            包含各状态时长、占比、切换次数的字典，如果track_id不存在则返回None
        """
        if track_id not in self.student_tracks:
            return None
        
        student_data = self.student_tracks[track_id]
        
        # 构建统计字典
        statistics = {
            'track_id': track_id,
            'first_seen_time': student_data.first_seen_time,
            'last_seen_time': student_data.last_seen_time,
            'total_duration': student_data.total_duration,
            'attention_ratio': student_data.get_attention_ratio(),
            'switch_count': student_data.switch_count,
            'record_count': len(student_data.behavior_history),
            'state_durations': {},
            'state_percentages': {},
            'state_counts': {}
        }
        
        # 添加各状态的详细信息
        for state in BehaviorState.get_all_states():
            state_name = BehaviorState.get_name(state)
            statistics['state_durations'][state_name] = student_data.state_durations.get(state, 0.0)
            statistics['state_percentages'][state_name] = student_data.get_state_percentage(state) * 100
            statistics['state_counts'][state_name] = student_data.state_counts.get(state, 0)
        
        return statistics
    
    def get_class_statistics(self) -> dict:
        """
        获取班级整体统计
        
        Returns:
            包含学生总数、状态分布、专注率的字典
        """
        return self.class_stats.to_dict()
    
    def calculate_attention_rate(self) -> float:
        """
        计算当前专注率
        
        Returns:
            当前专注率，范围0.0-1.0
        """
        return self.class_stats.get_current_attention_rate()
    
    def generate_report(self) -> dict:
        """
        生成完整分析报告
        
        Returns:
            包含所有学生和班级统计的完整报告字典
        """
        report = {
            'session_info': {
                'start_time': self.start_time,
                'end_time': self.current_time,
                'duration': self.current_time - self.start_time,
                'frame_count': self._frame_count,
                'total_students': len(self.student_tracks)
            },
            'class_statistics': self.get_class_statistics(),
            'student_statistics': []
        }
        
        # 添加所有学生的统计数据
        for track_id in sorted(self.student_tracks.keys()):
            student_stats = self.get_student_statistics(track_id)
            if student_stats:
                report['student_statistics'].append(student_stats)
        
        return report
    
    def reset(self):
        """重置分析数据"""
        self.student_tracks.clear()
        self.class_stats.reset()
        self.start_time = 0.0
        self.current_time = 0.0
        self._frame_count = 0
    
    def get_active_student_count(self) -> int:
        """
        获取活跃学生数量
        
        Returns:
            当前跟踪的学生总数
        """
        return len(self.student_tracks)
    
    def get_student_ids(self) -> List[int]:
        """
        获取所有学生的跟踪ID列表
        
        Returns:
            跟踪ID列表
        """
        return list(self.student_tracks.keys())
    
    def get_attention_rate_history(self) -> List[tuple]:
        """
        获取专注率历史记录
        
        Returns:
            专注率历史记录列表 [(timestamp, attention_rate)]
        """
        return self.class_stats.attention_rate_history.copy()
    
    def set_frame_rate(self, fps: int):
        """
        设置帧率
        
        Args:
            fps: 每秒帧数
        """
        if fps > 0:
            self.frame_interval = 1.0 / fps
