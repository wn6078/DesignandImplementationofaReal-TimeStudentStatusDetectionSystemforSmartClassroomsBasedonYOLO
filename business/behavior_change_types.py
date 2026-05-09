# -*- coding: utf-8 -*-
"""
行为变化类型模块

定义行为变化检测相关的枚举类型和数据类。
"""

from enum import IntEnum
from dataclasses import dataclass, field
from typing import Dict, Any, Optional
import uuid
import json
from core.behavior_state import BehaviorState


class ChangeType(IntEnum):
    """
    行为变化类型枚举
    
    定义5种学生行为变化类型。
    """
    ATTENTION_DECLINE = 1    # 注意力下降
    ATTENTION_RECOVERY = 2   # 注意力恢复
    FREQUENT_SWITCHING = 3   # 频繁切换
    PERSISTENT_ABNORMAL = 4  # 持续异常
    STATE_STABLE = 5         # 状态稳定
    
    @classmethod
    def get_name(cls, change_type: 'ChangeType') -> str:
        """获取变化类型的中文名称"""
        names = {
            cls.ATTENTION_DECLINE: "注意力下降",
            cls.ATTENTION_RECOVERY: "注意力恢复",
            cls.FREQUENT_SWITCHING: "频繁切换",
            cls.PERSISTENT_ABNORMAL: "持续异常",
            cls.STATE_STABLE: "状态稳定"
        }
        return names.get(change_type, "未知类型")


class AlertLevel(IntEnum):
    """
    告警级别枚举
    
    定义3个告警级别。
    """
    INFO = 1      # 信息
    WARNING = 2   # 警告
    CRITICAL = 3  # 严重
    
    @classmethod
    def get_name(cls, level: 'AlertLevel') -> str:
        """获取告警级别的中文名称"""
        names = {
            cls.INFO: "信息",
            cls.WARNING: "警告",
            cls.CRITICAL: "严重"
        }
        return names.get(level, "未知级别")


@dataclass
class BehaviorMetrics:
    """
    行为变化指标
    
    用于量化学生行为变化的各项指标。
    
    Attributes:
        switch_frequency: 状态切换频率（次/分钟）
        switch_count: 检测周期内切换次数
        attention_ratio: 当前专注率
        attention_change: 专注率变化量
        attention_trend: 专注度趋势（'up', 'down', 'stable'）
        dominant_state: 主导行为状态
        dominant_state_changed: 主导状态是否变化
        previous_dominant_state: 之前的主导状态
        abnormal_duration: 非专注状态持续时长（秒）
        abnormal_ratio: 非专注状态占比
    """
    switch_frequency: float = 0.0
    switch_count: int = 0
    attention_ratio: float = 0.0
    attention_change: float = 0.0
    attention_trend: str = 'stable'
    dominant_state: Optional[BehaviorState] = None
    dominant_state_changed: bool = False
    previous_dominant_state: Optional[BehaviorState] = None
    abnormal_duration: float = 0.0
    abnormal_ratio: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'switch_frequency': self.switch_frequency,
            'switch_count': self.switch_count,
            'attention_ratio': self.attention_ratio,
            'attention_change': self.attention_change,
            'attention_trend': self.attention_trend,
            'dominant_state': int(self.dominant_state) if self.dominant_state is not None else None,
            'dominant_state_name': BehaviorState.get_name(self.dominant_state) if self.dominant_state is not None else None,
            'dominant_state_changed': self.dominant_state_changed,
            'previous_dominant_state': int(self.previous_dominant_state) if self.previous_dominant_state is not None else None,
            'abnormal_duration': self.abnormal_duration,
            'abnormal_ratio': self.abnormal_ratio
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BehaviorMetrics':
        """从字典创建实例"""
        return cls(
            switch_frequency=data.get('switch_frequency', 0.0),
            switch_count=data.get('switch_count', 0),
            attention_ratio=data.get('attention_ratio', 0.0),
            attention_change=data.get('attention_change', 0.0),
            attention_trend=data.get('attention_trend', 'stable'),
            dominant_state=BehaviorState(data['dominant_state']) if data.get('dominant_state') is not None else None,
            dominant_state_changed=data.get('dominant_state_changed', False),
            previous_dominant_state=BehaviorState(data['previous_dominant_state']) if data.get('previous_dominant_state') is not None else None,
            abnormal_duration=data.get('abnormal_duration', 0.0),
            abnormal_ratio=data.get('abnormal_ratio', 0.0)
        )


@dataclass
class BehaviorChangeRecord:
    """
    行为变化记录
    
    存储单次行为变化检测的结果。
    
    Attributes:
        record_id: 记录ID（UUID）
        track_id: 学生跟踪ID
        detection_time: 检测时间戳
        change_type: 变化类型（ChangeType枚举）
        severity: 严重程度（0.0-1.0）
        metrics: 变化指标字典
        description: 变化描述
        alert_level: 告警级别（AlertLevel枚举或None）
    """
    track_id: int
    detection_time: float
    change_type: ChangeType
    severity: float
    metrics: Dict[str, Any] = field(default_factory=dict)
    description: str = ""
    alert_level: Optional[AlertLevel] = None
    record_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'record_id': self.record_id,
            'track_id': self.track_id,
            'detection_time': self.detection_time,
            'change_type': int(self.change_type),
            'change_type_name': ChangeType.get_name(self.change_type),
            'severity': self.severity,
            'metrics': self.metrics,
            'description': self.description,
            'alert_level': int(self.alert_level) if self.alert_level is not None else None,
            'alert_level_name': AlertLevel.get_name(self.alert_level) if self.alert_level is not None else None
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BehaviorChangeRecord':
        """从字典创建实例"""
        return cls(
            record_id=data.get('record_id', str(uuid.uuid4())),
            track_id=data['track_id'],
            detection_time=data['detection_time'],
            change_type=ChangeType(data['change_type']),
            severity=data['severity'],
            metrics=data.get('metrics', {}),
            description=data.get('description', ''),
            alert_level=AlertLevel(data['alert_level']) if data.get('alert_level') is not None else None
        )
    
    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False)
    
    @classmethod
    def from_json(cls, json_str: str) -> 'BehaviorChangeRecord':
        """从JSON字符串创建实例"""
        data = json.loads(json_str)
        return cls.from_dict(data)
