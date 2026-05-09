# -*- coding: utf-8 -*-
"""
检测结果数据类模块

定义单个检测结果的数据结构，包含边界框、置信度、行为状态和类别ID。
"""

from dataclasses import dataclass
from typing import List, Dict, Any

from core.behavior_state import BehaviorState


@dataclass
class DetectionResult:
    """
    单个检测结果数据类
    
    Attributes:
        bbox: 边界框坐标 [x1, y1, x2, y2]
        confidence: 检测置信度 (0.0 - 1.0)
        behavior_state: 行为状态枚举值
        class_id: 类别ID
        track_id: 跟踪ID（可选，默认-1表示未分配）
    """
    
    bbox: List[float]              # [x1, y1, x2, y2]
    confidence: float              # 0.0 - 1.0
    behavior_state: BehaviorState  # 行为状态
    class_id: int                  # 类别ID
    track_id: int = -1             # 跟踪ID（默认-1表示未分配）
    
    def __post_init__(self):
        """数据验证"""
        # 确保bbox是列表且有4个元素
        if not isinstance(self.bbox, list) or len(self.bbox) != 4:
            raise ValueError("bbox must be a list with 4 elements [x1, y1, x2, y2]")
        
        # 确保置信度在有效范围内
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0.0 and 1.0")
    
    def to_dict(self) -> Dict[str, Any]:
        """
        转换为字典
        
        Returns:
            包含所有属性的字典
        """
        return {
            "bbox": self.bbox,
            "confidence": self.confidence,
            "behavior_state": self.behavior_state.value,
            "behavior_state_name": BehaviorState.get_name(self.behavior_state.value),
            "class_id": self.class_id,
            "track_id": self.track_id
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
