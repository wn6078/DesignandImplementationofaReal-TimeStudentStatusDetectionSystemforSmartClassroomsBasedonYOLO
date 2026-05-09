# -*- coding: utf-8 -*-
"""
告警规则引擎模块

定义和评估行为变化告警规则。
"""

from typing import List, Callable, Optional, Dict, Any
import uuid
from dataclasses import dataclass
from business.behavior_change_types import BehaviorChangeRecord, ChangeType, AlertLevel


@dataclass
class AlertRule:
    """
    告警规则
    
    定义触发告警的条件和告警级别。
    
    Attributes:
        change_type: 变化类型
        alert_level: 告警级别
        conditions: 条件函数列表
        description: 规则描述
    """
    change_type: ChangeType
    alert_level: AlertLevel
    conditions: List[Callable[[BehaviorChangeRecord], bool]]
    description: str = ""
    
    def evaluate(self, change_record: BehaviorChangeRecord) -> bool:
        """
        评估是否触发告警
        
        Args:
            change_record: BehaviorChangeRecord实例
        
        Returns:
            是否触发告警
        """
        if change_record.change_type != self.change_type:
            return False
        
        for condition in self.conditions:
            if not condition(change_record):
                return False
        
        return True


# 默认告警规则
DEFAULT_ALERT_RULES = [
    # Critical: 专注度下降超过30%且严重程度≥0.8
    AlertRule(
        change_type=ChangeType.ATTENTION_DECLINE,
        alert_level=AlertLevel.CRITICAL,
        conditions=[
            lambda r: r.severity >= 0.8,
            lambda r: r.metrics.get('attention_change', 0) <= -0.3
        ],
        description="严重注意力下降"
    ),
    
    # Warning: 状态切换频率严重程度≥0.5
    AlertRule(
        change_type=ChangeType.FREQUENT_SWITCHING,
        alert_level=AlertLevel.WARNING,
        conditions=[
            lambda r: r.severity >= 0.5
        ],
        description="频繁切换状态"
    ),
    
    # Warning: 持续异常超过5分钟
    AlertRule(
        change_type=ChangeType.PERSISTENT_ABNORMAL,
        alert_level=AlertLevel.WARNING,
        conditions=[
            lambda r: r.metrics.get('abnormal_duration', 0) >= 300
        ],
        description="持续异常行为"
    ),
    
    # Info: 检测到注意力恢复
    AlertRule(
        change_type=ChangeType.ATTENTION_RECOVERY,
        alert_level=AlertLevel.INFO,
        conditions=[
            lambda r: r.metrics.get('attention_change', 0) >= 0.2
        ],
        description="注意力恢复"
    )
]


def evaluate_alert_rules(change_record: BehaviorChangeRecord, 
                         rules: Optional[List[AlertRule]] = None) -> Optional[AlertLevel]:
    """
    评估告警规则
    
    Args:
        change_record: 行为变化记录
        rules: 告警规则列表（None表示使用默认规则）
    
    Returns:
        触发的告警级别，如果没有触发则返回None
    """
    if rules is None:
        rules = DEFAULT_ALERT_RULES
    
    # 按告警级别从高到低评估
    for rule in sorted(rules, key=lambda r: -r.alert_level):
        if rule.evaluate(change_record):
            return rule.alert_level
    
    return None


@dataclass
class Alert:
    """
    告警对象
    
    Attributes:
        alert_id: 告警ID
        track_id: 学生跟踪ID
        alert_level: 告警级别
        alert_type: 告警类型
        timestamp: 时间戳
        message: 告警消息
        details: 详细信息
    """
    alert_id: str
    track_id: int
    alert_level: AlertLevel
    alert_type: str
    timestamp: float
    message: str
    details: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            'alert_id': self.alert_id,
            'track_id': self.track_id,
            'alert_level': int(self.alert_level),
            'alert_level_name': AlertLevel.get_name(self.alert_level),
            'alert_type': self.alert_type,
            'timestamp': self.timestamp,
            'message': self.message,
            'details': self.details
        }


def generate_alert(change_record: BehaviorChangeRecord, alert_level: AlertLevel) -> Alert:
    """
    生成告警对象
    
    Args:
        change_record: BehaviorChangeRecord实例
        alert_level: AlertLevel枚举值
    
    Returns:
        Alert对象
    """
    message = format_alert_message(change_record, alert_level)
    
    alert = Alert(
        alert_id=str(uuid.uuid4()),
        track_id=change_record.track_id,
        alert_level=alert_level,
        alert_type='behavior_change',
        timestamp=change_record.detection_time,
        message=message,
        details={
            'change_type': change_record.change_type.name,
            'change_type_name': ChangeType.get_name(change_record.change_type),
            'severity': change_record.severity,
            'metrics': change_record.metrics,
            'description': change_record.description
        }
    )
    
    return alert


def format_alert_message(change_record: BehaviorChangeRecord, alert_level: AlertLevel) -> str:
    """
    格式化告警消息
    
    Args:
        change_record: 行为变化记录
        alert_level: 告警级别
    
    Returns:
        格式化的告警消息
    """
    level_prefix = {
        AlertLevel.CRITICAL: "【严重】",
        AlertLevel.WARNING: "【警告】",
        AlertLevel.INFO: "【信息】"
    }
    
    prefix = level_prefix.get(alert_level, "")
    
    # 根据变化类型生成建议
    suggestions = {
        ChangeType.ATTENTION_DECLINE: "建议：关注该学生，可能需要调整教学方式或提供帮助",
        ChangeType.ATTENTION_RECOVERY: "该学生注意力已恢复，继续保持",
        ChangeType.FREQUENT_SWITCHING: "建议：该学生可能感到不适或困惑，需要关注",
        ChangeType.PERSISTENT_ABNORMAL: "建议：该学生长时间处于非专注状态，需要及时干预",
        ChangeType.STATE_STABLE: "该学生状态稳定"
    }
    
    suggestion = suggestions.get(change_record.change_type, "")
    
    message = f"{prefix}{change_record.description}"
    if suggestion:
        message += f" - {suggestion}"
    
    return message


def create_custom_rule(change_type: ChangeType, 
                      alert_level: AlertLevel,
                      conditions: List[Callable[[BehaviorChangeRecord], bool]],
                      description: str = "") -> AlertRule:
    """
    创建自定义告警规则
    
    Args:
        change_type: 变化类型
        alert_level: 告警级别
        conditions: 条件函数列表
        description: 规则描述
    
    Returns:
        AlertRule实例
    """
    return AlertRule(
        change_type=change_type,
        alert_level=alert_level,
        conditions=conditions,
        description=description
    )


def get_default_rules() -> List[AlertRule]:
    """
    获取默认告警规则
    
    Returns:
        默认告警规则列表
    """
    return DEFAULT_ALERT_RULES.copy()


def merge_rules(custom_rules: List[AlertRule], 
                use_defaults: bool = True) -> List[AlertRule]:
    """
    合并自定义规则和默认规则
    
    Args:
        custom_rules: 自定义规则列表
        use_defaults: 是否使用默认规则
    
    Returns:
        合并后的规则列表
    """
    if use_defaults:
        return DEFAULT_ALERT_RULES + custom_rules
    return custom_rules
