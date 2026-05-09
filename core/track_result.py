# -*- coding: utf-8 -*-
"""
跟踪结果数据类模块

定义单个跟踪结果的数据结构，包含跟踪ID、边界框、行为状态、置信度和确认状态。
"""

from dataclasses import dataclass
from typing import List, Dict, Any

from core.behavior_state import BehaviorState


@dataclass
class TrackResult:
    """
    单个跟踪结果数据类
    
    Attributes:
        track_id: 唯一跟踪ID
        bbox: 边界框坐标 [x1, y1, x2, y2]
        behavior_state: 当前行为状态
        confidence: 置信度 (0.0 - 1.0)
        is_confirmed: 是否为确认的跟踪目标
    """
    
    track_id: int                  # 唯一跟踪ID
    bbox: List[float]              # [x1, y1, x2, y2]
    behavior_state: BehaviorState  # 当前行为状态
    confidence: float              # 置信度
    is_confirmed: bool             # 是否为确认的跟踪目标
    
    def __post_init__(self):
        """数据验证"""
        # 确保bbox是列表且有4个元素
        if not isinstance(self.bbox, list) or len(self.bbox) != 4:
            raise ValueError("bbox must be a list with 4 elements [x1, y1, x2, y2]")
        
        # 确保置信度在有效范围内
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0.0 and 1.0")
        
        # 确保track_id是非负整数
        if not isinstance(self.track_id, int) or self.track_id < 0:
            raise ValueError("track_id must be a non-negative integer")
    
    def to_dict(self) -> Dict[str, Any]:
        """
        转换为字典
        
        Returns:
            包含所有属性的字典
        """
        return {
            "track_id": self.track_id,
            "bbox": self.bbox,
            "behavior_state": self.behavior_state.value,
            "behavior_state_name": BehaviorState.get_name(self.behavior_state.value),
            "confidence": self.confidence,
            "is_confirmed": self.is_confirmed
        }
    
    @property
    def width(self) -> float:
        """获取边界框宽度"""
        return self.bbox[2] - self.bbox[0]
    
    @property
    def height(self) -> float:
        """获取边界框高度"""
        return self.bbox[3] - self.bbox[1]
    
    @property
    def center(self) -> tuple:
        """获取边界框中心点坐标"""
        cx = (self.bbox[0] + self.bbox[2]) / 2
        cy = (self.bbox[1] + self.bbox[3]) / 2
        return (cx, cy)
    
    @property
    def area(self) -> float:
        """获取边界框面积"""
        return self.width * self.height
