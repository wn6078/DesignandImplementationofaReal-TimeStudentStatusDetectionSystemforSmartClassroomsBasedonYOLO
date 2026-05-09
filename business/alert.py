# -*- coding: utf-8 -*-
"""
告警模块

实现告警规则管理和告警事件检测功能，支持个体告警和班级告警。
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional
import time
import uuid


@dataclass
class AlertRule:
    """
    告警规则数据类
    
    定义告警触发的条件和规则类型。
    
    Attributes:
        rule_id: 规则唯一标识符
        rule_type: 规则类型，'individual'（个体）或'class'（班级）
        condition: 触发条件字典，包含具体的判断条件
        enabled: 是否启用该规则
        description: 规则描述
    """
    
    rule_id: str
    rule_type: str                 # 'individual' or 'class'
    condition: dict                # 触发条件
    enabled: bool = True
    description: str = ""
    
    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            'rule_id': self.rule_id,
            'rule_type': self.rule_type,
            'condition': self.condition,
            'enabled': self.enabled,
            'description': self.description
        }


@dataclass
class AlertEvent:
    """
    告警事件数据类
    
    记录触发的告警事件信息。
    
    Attributes:
        event_id: 事件唯一标识符
        timestamp: 触发时间戳
        rule_id: 触发的规则ID
        track_id: 相关学生的跟踪ID（个体告警时有值）
        message: 告警消息
        severity: 严重程度，'low'、'medium'或'high'
    """
    
    event_id: str
    timestamp: float
    rule_id: str
    track_id: Optional[int]        # 个体告警时有值
    message: str
    severity: str                  # 'low', 'medium', 'high'
    
    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            'event_id': self.event_id,
            'timestamp': self.timestamp,
            'rule_id': self.rule_id,
            'track_id': self.track_id,
            'message': self.message,
            'severity': self.severity
        }


class AlertModule:
    """
    告警模块
    
    管理告警规则，检测并记录告警事件。支持个体告警（针对单个学生）
    和班级告警（针对整体情况）。
    """
    
    def __init__(self):
        """初始化告警模块"""
        self.rules: List[AlertRule] = []
        self.alert_history: List[AlertEvent] = []
        self.active_alerts: List[AlertEvent] = []
        
        # 个体状态计时器：{track_id: {state_key: duration}}
        self._individual_state_timers: Dict[int, Dict[str, float]] = {}
        
        # 班级状态计时器：{condition_key: duration}
        self._class_state_timers: Dict[str, float] = {}
        
        # 上次检查时间
        self._last_check_time: float = 0.0
    
    def add_rule(self, rule: AlertRule):
        """
        添加告警规则
        
        Args:
            rule: AlertRule对象
        """
        # 检查是否已存在相同ID的规则
        existing_rule = next((r for r in self.rules if r.rule_id == rule.rule_id), None)
        if existing_rule:
            # 更新现有规则
            self.rules.remove(existing_rule)
        
        self.rules.append(rule)
    
    def remove_rule(self, rule_id: str):
        """
        移除告警规则
        
        Args:
            rule_id: 规则ID
        """
        self.rules = [r for r in self.rules if r.rule_id != rule_id]
    
    def check_alerts(self, student_data: dict, class_data: dict, 
                    current_time: float = None) -> List[AlertEvent]:
        """
        检查是否触发告警
        
        Args:
            student_data: 学生数据字典，格式为 {track_id: StudentTrackData}
            class_data: 班级数据字典，包含整体统计信息
            current_time: 当前时间戳（可选，默认使用time.time()）
            
        Returns:
            新触发的AlertEvent列表
        """
        if current_time is None:
            current_time = time.time()
        
        # 计算时间间隔（用于累积计时）
        if self._last_check_time > 0:
            time_delta = current_time - self._last_check_time
        else:
            time_delta = 0.0
        
        self._last_check_time = current_time
        
        new_alerts = []
        
        # 调试日志
        import logging
        logger = logging.getLogger(__name__)
        logger.debug(f"[AlertModule] 检查告警: {len(self.rules)}个规则, {len(student_data)}个学生")
        
        # 检查所有启用的规则
        for rule in self.rules:
            if not rule.enabled:
                continue
            
            logger.debug(f"[AlertModule] 检查规则: {rule.rule_id} ({rule.rule_type})")
            
            if rule.rule_type == 'individual':
                # 检查个体告警规则
                individual_alerts = self._check_individual_rule(rule, student_data, time_delta, current_time)
                if individual_alerts:
                    logger.info(f"[AlertModule] 规则 {rule.rule_id} 触发了 {len(individual_alerts)} 个告警")
                new_alerts.extend(individual_alerts)
            
            elif rule.rule_type == 'class':
                # 检查班级告警规则
                class_alerts = self._check_class_rule(rule, class_data, time_delta, current_time)
                if class_alerts:
                    logger.info(f"[AlertModule] 规则 {rule.rule_id} 触发了 {len(class_alerts)} 个告警")
                new_alerts.extend(class_alerts)
        
        # 将新告警添加到历史和活跃列表
        self.alert_history.extend(new_alerts)
        self.active_alerts.extend(new_alerts)
        
        if new_alerts:
            logger.info(f"[AlertModule] 本次检查共触发 {len(new_alerts)} 个新告警")
        
        return new_alerts
    
    def _check_individual_rule(self, rule: AlertRule, student_data: dict, 
                               time_delta: float, current_time: float) -> List[AlertEvent]:
        """
        检查个体告警规则
        
        Args:
            rule: 告警规则
            student_data: 学生数据字典
            time_delta: 时间间隔（秒）
            current_time: 当前时间戳
            
        Returns:
            触发的AlertEvent列表
        """
        alerts = []
        condition = rule.condition
        
        # 获取条件参数
        behavior_state = condition.get('behavior_state')
        duration_threshold = condition.get('duration', 0)  # 持续时间阈值（秒）
        
        # 遍历所有学生
        for track_id, student in student_data.items():
            # 初始化该学生的计时器
            if track_id not in self._individual_state_timers:
                self._individual_state_timers[track_id] = {}
            
            # 构建状态键
            state_key = f"{behavior_state}"
            
            # 检查学生当前是否处于目标状态
            if hasattr(student, 'behavior_history') and len(student.behavior_history) > 0:
                latest_record = student.behavior_history[-1]
                current_state = latest_record.behavior_state
                
                if int(current_state) == behavior_state:
                    # 累积时间
                    if state_key not in self._individual_state_timers[track_id]:
                        self._individual_state_timers[track_id][state_key] = 0.0
                    
                    self._individual_state_timers[track_id][state_key] += time_delta
                    
                    # 检查是否超过阈值
                    if self._individual_state_timers[track_id][state_key] >= duration_threshold:
                        # 检查是否已经有活跃告警（避免重复告警）
                        existing_alert = next(
                            (a for a in self.active_alerts 
                             if a.rule_id == rule.rule_id and a.track_id == track_id),
                            None
                        )
                        
                        if not existing_alert:
                            # 创建告警事件
                            from core.behavior_state import BehaviorState
                            state_name = BehaviorState.get_name(behavior_state)
                            
                            event = AlertEvent(
                                event_id=str(uuid.uuid4()),
                                timestamp=current_time,
                                rule_id=rule.rule_id,
                                track_id=track_id,
                                message=f"学生 {track_id} {state_name}超过 {duration_threshold} 秒",
                                severity=condition.get('severity', 'medium')
                            )
                            alerts.append(event)
                else:
                    # 状态改变，重置计时器
                    if state_key in self._individual_state_timers[track_id]:
                        self._individual_state_timers[track_id][state_key] = 0.0
        
        return alerts
    
    def _check_class_rule(self, rule: AlertRule, class_data: dict, 
                         time_delta: float, current_time: float) -> List[AlertEvent]:
        """
        检查班级告警规则
        
        Args:
            rule: 告警规则
            class_data: 班级数据字典
            time_delta: 时间间隔（秒）
            current_time: 当前时间戳
            
        Returns:
            触发的AlertEvent列表
        """
        alerts = []
        condition = rule.condition
        
        # 获取条件参数
        metric = condition.get('metric')  # 监控指标，如'attention_rate'
        threshold = condition.get('threshold', 0.0)  # 阈值
        duration = condition.get('duration', 0)  # 持续时间（秒）
        comparison = condition.get('comparison', 'less_than')  # 比较方式
        
        # 构建条件键
        condition_key = f"{metric}_{comparison}_{threshold}"
        
        # 获取当前指标值
        current_value = class_data.get(metric, 0.0)
        
        # 判断是否满足条件
        condition_met = False
        if comparison == 'less_than':
            condition_met = current_value < threshold
        elif comparison == 'greater_than':
            condition_met = current_value > threshold
        elif comparison == 'equals':
            condition_met = abs(current_value - threshold) < 0.01
        
        if condition_met:
            # 累积时间
            if condition_key not in self._class_state_timers:
                self._class_state_timers[condition_key] = 0.0
            
            self._class_state_timers[condition_key] += time_delta
            
            # 检查是否超过持续时间阈值
            if self._class_state_timers[condition_key] >= duration:
                # 检查是否已经有活跃告警
                existing_alert = next(
                    (a for a in self.active_alerts 
                     if a.rule_id == rule.rule_id and a.track_id is None),
                    None
                )
                
                if not existing_alert:
                    # 创建告警事件
                    event = AlertEvent(
                        event_id=str(uuid.uuid4()),
                        timestamp=current_time,
                        rule_id=rule.rule_id,
                        track_id=None,
                        message=f"班级{metric}为{current_value:.2f}，{comparison}阈值{threshold}，持续{duration}秒",
                        severity=condition.get('severity', 'high')
                    )
                    alerts.append(event)
        else:
            # 条件不满足，重置计时器
            if condition_key in self._class_state_timers:
                self._class_state_timers[condition_key] = 0.0
        
        return alerts
    
    def get_active_alerts(self) -> List[AlertEvent]:
        """
        获取当前活跃告警
        
        Returns:
            活跃的AlertEvent列表
        """
        return self.active_alerts.copy()
    
    def clear_alert(self, event_id: str):
        """
        清除告警
        
        Args:
            event_id: 事件ID
        """
        self.active_alerts = [a for a in self.active_alerts if a.event_id != event_id]
    
    def get_alert_history(self, start_time: float = None, 
                         end_time: float = None) -> List[AlertEvent]:
        """
        获取告警历史
        
        Args:
            start_time: 开始时间戳（可选）
            end_time: 结束时间戳（可选）
            
        Returns:
            符合时间范围的AlertEvent列表
        """
        if start_time is None and end_time is None:
            return self.alert_history.copy()
        
        filtered_alerts = []
        for alert in self.alert_history:
            if start_time is not None and alert.timestamp < start_time:
                continue
            if end_time is not None and alert.timestamp > end_time:
                continue
            filtered_alerts.append(alert)
        
        return filtered_alerts
    
    def reset(self):
        """重置告警模块状态"""
        self.active_alerts.clear()
        self._individual_state_timers.clear()
        self._class_state_timers.clear()
        self._last_check_time = 0.0
    
    def get_rules(self) -> List[AlertRule]:
        """
        获取所有规则
        
        Returns:
            AlertRule列表
        """
        return self.rules.copy()
