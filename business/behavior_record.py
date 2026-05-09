# -*- coding: utf-8 -*-
"""
行为记录数据类模块

定义BehaviorRecord数据类，用于存储单个时间点的学生行为记录。
"""

from dataclasses import dataclass
from typing import List
from core.behavior_state import BehaviorState


@dataclass
class BehaviorRecord:
    """
    行为记录数据类
    
    存储单个时间点的学生行为状态记录，包含时间戳、帧ID、行为状态和边界框信息。
    
    Attributes:
        timestamp: 时间戳（秒），相对于分析开始时间
        frame_id: 帧ID，用于标识视频中的具体帧
        behavior_state: 行为状态，BehaviorState枚举值
        bbox: 边界框坐标 [x1, y1, x2, y2]，表示学生在帧中的位置
        track_id: 跟踪ID，用于标识学生的唯一编号（可选）
        confidence: 检测置信度（可选）
    """
    
    timestamp: float               # 时间戳（秒）
    frame_id: int                  # 帧ID
    behavior_state: BehaviorState  # 行为状态
    bbox: List[float]              # 边界框坐标 [x1, y1, x2, y2]
    track_id: int = -1             # 跟踪ID（默认-1表示未分配）
    confidence: float = 0.0        # 检测置信度（默认0.0）
    
    def to_dict(self) -> dict:
        """
        转换为字典格式
        
        Returns:
            包含所有属性的字典，behavior_state转换为整数值
        """
        return {
            'timestamp': self.timestamp,
            'frame_id': self.frame_id,
            'behavior_state': int(self.behavior_state),
            'behavior_state_name': BehaviorState.get_name(self.behavior_state),
            'bbox': self.bbox,
            'track_id': self.track_id,
            'confidence': self.confidence
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'BehaviorRecord':
        """
        从字典创建BehaviorRecord实例
        
        Args:
            data: 包含行为记录数据的字典
            
        Returns:
            BehaviorRecord实例
        """
        return cls(
            timestamp=data['timestamp'],
            frame_id=data['frame_id'],
            behavior_state=BehaviorState(data['behavior_state']),
            bbox=data['bbox'],
            track_id=data.get('track_id', -1),
            confidence=data.get('confidence', 0.0)
        )
