# -*- coding: utf-8 -*-
"""
行为变化检测器模块

实现分钟级的学生行为变化检测功能。
"""

import time
from typing import Dict, List, Optional, Any
from PyQt5.QtCore import QTimer, QObject
from business.behavior_change_types import (
    BehaviorChangeRecord, BehaviorMetrics, ChangeType, AlertLevel
)
from business.behavior_metrics import calculate_behavior_metrics
from business.change_detection_algorithms import (
    identify_change_type, generate_change_description
)
from business.alert_rules import (
    evaluate_alert_rules, generate_alert, DEFAULT_ALERT_RULES
)
from business.detection_config import (
    DEFAULT_DETECTION_CONFIG, validate_detection_config, DetectionConfigError
)
from utils.log_manager import LogManager


class BehaviorChangeDetector(QObject):
    """
    行为变化检测器
    
    使用QTimer实现定时检测，分析学生行为变化并生成告警。
    
    Attributes:
        analyzer: AnalysisModule实例，提供学生跟踪数据
        data_manager: DataPersistenceModule实例，用于数据持久化
        detection_timer: QTimer实例，定时触发检测
        detection_interval: 检测间隔（毫秒）
        config: 检测配置参数
        last_detection_time: 上次检测时间戳
        detection_history: 检测历史记录 {track_id: [BehaviorChangeRecord]}
        previous_metrics: 上次检测的指标 {track_id: BehaviorMetrics}
        is_running: 是否正在运行
        is_paused: 是否已暂停
        error_count: 错误计数
        max_error_count: 最大错误次数
    """
    
    def __init__(self, analyzer, data_manager, config: Optional[Dict[str, Any]] = None):
        """
        初始化行为变化检测器
        
        Args:
            analyzer: AnalysisModule实例
            data_manager: DataPersistenceModule实例
            config: 检测配置参数（可选）
        """
        super().__init__()
        
        self.analyzer = analyzer
        self.data_manager = data_manager
        
        # 加载配置
        if config is None:
            config = DEFAULT_DETECTION_CONFIG.copy()
        
        try:
            validate_detection_config(config)
            self.config = config
        except DetectionConfigError as e:
            self.logger = LogManager.setup_logger('BehaviorChangeDetector', 'logs/app.log')
            self.logger.error(f"配置验证失败，使用默认配置: {str(e)}")
            self.config = DEFAULT_DETECTION_CONFIG.copy()
        
        # 初始化定时器
        self.detection_timer = QTimer(self)
        self.detection_timer.timeout.connect(self._on_detection_timer)
        self.detection_interval = self.config.get('detection_interval', 60) * 1000  # 转换为毫秒
        
        # 初始化状态
        self.last_detection_time = 0.0
        self.detection_history: Dict[int, List[BehaviorChangeRecord]] = {}
        self.previous_metrics: Dict[int, BehaviorMetrics] = {}
        self.is_running = False
        self.is_paused = False
        
        # 错误处理
        self.error_count = 0
        self.max_error_count = 5
        
        # 日志
        self.logger = LogManager.setup_logger('BehaviorChangeDetector', 'logs/app.log')
        self.logger.info(f"行为变化检测器初始化完成，检测间隔: {self.config.get('detection_interval', 60)}秒")
    
    def start_detection(self):
        """启动定时检测"""
        if self.is_running:
            self.logger.warning("检测器已在运行中")
            return
        
        self.is_running = True
        self.is_paused = False
        self.last_detection_time = time.time()
        self.error_count = 0
        
        self.detection_timer.start(self.detection_interval)
        self.logger.info(f"行为变化检测已启动，间隔: {self.detection_interval / 1000}秒")
    
    def stop_detection(self):
        """停止定时检测"""
        if not self.is_running:
            self.logger.warning("检测器未在运行")
            return
        
        self.is_running = False
        self.is_paused = False
        self.detection_timer.stop()
        
        self.logger.info("行为变化检测已停止")
    
    def pause_detection(self):
        """暂停检测"""
        if not self.is_running:
            self.logger.warning("检测器未在运行")
            return
        
        if self.is_paused:
            self.logger.warning("检测器已暂停")
            return
        
        self.is_paused = True
        self.detection_timer.stop()
        self.logger.info("行为变化检测已暂停")
    
    def resume_detection(self):
        """恢复检测"""
        if not self.is_running:
            self.logger.warning("检测器未在运行")
            return
        
        if not self.is_paused:
            self.logger.warning("检测器未暂停")
            return
        
        self.is_paused = False
        self.detection_timer.start(self.detection_interval)
        self.logger.info("行为变化检测已恢复")
    
    def set_detection_interval(self, interval_seconds: int):
        """
        设置检测间隔
        
        Args:
            interval_seconds: 检测间隔（秒）
        """
        try:
            # 验证间隔值
            min_interval = self.config.get('min_interval', 30)
            max_interval = self.config.get('max_interval', 300)
            
            if not (min_interval <= interval_seconds <= max_interval):
                raise DetectionConfigError(
                    f"检测间隔必须在 {min_interval}-{max_interval} 秒之间"
                )
            
            self.detection_interval = interval_seconds * 1000  # 转换为毫秒
            self.config['detection_interval'] = interval_seconds
            
            # 如果正在运行，重启定时器
            if self.is_running and not self.is_paused:
                self.detection_timer.stop()
                self.detection_timer.start(self.detection_interval)
            
            self.logger.info(f"检测间隔已更新为: {interval_seconds}秒")
            
        except DetectionConfigError as e:
            self.logger.error(f"设置检测间隔失败: {str(e)}")
            raise
    
    def set_config(self, config: Dict[str, Any]):
        """
        更新配置参数
        
        Args:
            config: 新的配置参数
        """
        try:
            validate_detection_config(config)
            self.config = config
            
            # 更新检测间隔
            new_interval = config.get('detection_interval', 60)
            if new_interval * 1000 != self.detection_interval:
                self.set_detection_interval(new_interval)
            
            self.logger.info("检测配置已更新")
            
        except DetectionConfigError as e:
            self.logger.error(f"更新配置失败: {str(e)}")
            raise

    
    def _on_detection_timer(self):
        """定时器回调 - 触发检测"""
        if self.is_paused:
            return
        
        try:
            self.detect_changes()
            self.error_count = 0  # 重置错误计数
            
        except Exception as e:
            self.logger.error(f"检测过程发生错误: {str(e)}")
            self.error_count += 1
            
            # 如果连续错误过多，暂停检测
            if self.error_count >= self.max_error_count:
                self.logger.error(f"检测错误次数过多({self.error_count})，暂停检测")
                self.pause_detection()
    
    def detect_changes(self) -> List[BehaviorChangeRecord]:
        """
        执行行为变化检测
        
        Returns:
            检测到的行为变化记录列表
        """
        current_time = time.time()
        time_window = self.config.get('analysis_window', 120)
        
        # 获取所有学生的跟踪数据
        student_tracks = self.analyzer.student_tracks
        
        if not student_tracks:
            self.logger.debug("没有学生跟踪数据，跳过检测")
            return []
        
        change_records = []
        
        # 分析每个学生的行为变化
        for track_id, student_data in student_tracks.items():
            try:
                record = self._analyze_student_change(
                    track_id, 
                    student_data, 
                    time_window,
                    current_time
                )
                
                if record is not None:
                    change_records.append(record)
                    
                    # 保存到历史记录
                    if track_id not in self.detection_history:
                        self.detection_history[track_id] = []
                    self.detection_history[track_id].append(record)
                    
                    # 检查告警规则
                    alert = self._check_alert_rules(record)
                    if alert is not None:
                        self.logger.info(f"触发告警: {alert.message}")
                    
            except Exception as e:
                self.logger.error(f"分析学生{track_id}的行为变化失败: {str(e)}")
                continue
        
        # 批量保存到数据库
        if change_records and self.data_manager:
            try:
                session_id = getattr(self.analyzer, 'session_id', None)
                if session_id:
                    self.data_manager.save_batch_behavior_change_records(
                        session_id, 
                        change_records
                    )
            except Exception as e:
                self.logger.error(f"保存行为变化记录失败: {str(e)}")
        
        self.last_detection_time = current_time
        
        if change_records:
            self.logger.info(f"检测到 {len(change_records)} 个行为变化")
        
        return change_records
    
    def _analyze_student_change(self, track_id: int, student_data, 
                               time_window: float, current_time: float) -> Optional[BehaviorChangeRecord]:
        """
        分析单个学生的行为变化
        
        Args:
            track_id: 学生跟踪ID
            student_data: StudentTrackData实例
            time_window: 分析时间窗口（秒）
            current_time: 当前时间戳
        
        Returns:
            BehaviorChangeRecord实例或None（如果没有检测到变化）
        """
        # 获取之前的指标
        previous_metrics = self.previous_metrics.get(track_id)
        
        # 计算当前指标
        current_metrics = calculate_behavior_metrics(
            student_data,
            time_window,
            previous_metrics
        )
        
        # 保存当前指标供下次使用
        self.previous_metrics[track_id] = current_metrics
        
        # 识别变化类型
        change_result = identify_change_type(current_metrics, self.config)
        
        if change_result is None:
            return None
        
        change_type, severity = change_result
        
        # 创建变化记录
        description = generate_change_description(change_type, current_metrics, track_id)
        
        record = BehaviorChangeRecord(
            track_id=track_id,
            detection_time=current_time,
            change_type=change_type,
            severity=severity,
            metrics=current_metrics.to_dict(),
            description=description
        )
        
        return record
    
    def _check_alert_rules(self, change_record: BehaviorChangeRecord) -> Optional[Any]:
        """
        检查告警规则
        
        Args:
            change_record: 行为变化记录
        
        Returns:
            Alert对象或None
        """
        if not self.config.get('enable_alerts', True):
            return None
        
        # 评估告警规则
        alert_level = evaluate_alert_rules(change_record, DEFAULT_ALERT_RULES)
        
        if alert_level is None:
            return None
        
        # 更新记录的告警级别
        change_record.alert_level = alert_level
        
        # 生成告警对象
        alert = generate_alert(change_record, alert_level)
        
        return alert
    
    def get_change_history(self, track_id: int) -> List[BehaviorChangeRecord]:
        """
        获取学生的变化历史
        
        Args:
            track_id: 学生跟踪ID
        
        Returns:
            变化记录列表
        """
        return self.detection_history.get(track_id, [])
    
    def get_recent_changes(self, minutes: int = 5) -> List[BehaviorChangeRecord]:
        """
        获取最近N分钟的变化
        
        Args:
            minutes: 时间范围（分钟）
        
        Returns:
            变化记录列表
        """
        current_time = time.time()
        cutoff_time = current_time - (minutes * 60)
        
        recent_changes = []
        for track_id, records in self.detection_history.items():
            for record in records:
                if record.detection_time >= cutoff_time:
                    recent_changes.append(record)
        
        # 按时间排序
        recent_changes.sort(key=lambda r: r.detection_time, reverse=True)
        
        return recent_changes
    
    def clear_history(self):
        """清空历史记录"""
        self.detection_history.clear()
        self.previous_metrics.clear()
        self.logger.info("检测历史记录已清空")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取检测统计信息
        
        Returns:
            统计信息字典
        """
        total_records = sum(len(records) for records in self.detection_history.values())
        
        # 统计各类型变化的数量
        change_type_counts = {}
        alert_level_counts = {}
        
        for records in self.detection_history.values():
            for record in records:
                # 统计变化类型
                type_name = ChangeType.get_name(record.change_type)
                change_type_counts[type_name] = change_type_counts.get(type_name, 0) + 1
                
                # 统计告警级别
                if record.alert_level is not None:
                    level_name = AlertLevel.get_name(record.alert_level)
                    alert_level_counts[level_name] = alert_level_counts.get(level_name, 0) + 1
        
        return {
            'is_running': self.is_running,
            'is_paused': self.is_paused,
            'detection_interval': self.config.get('detection_interval', 60),
            'total_students': len(self.detection_history),
            'total_records': total_records,
            'change_type_counts': change_type_counts,
            'alert_level_counts': alert_level_counts,
            'last_detection_time': self.last_detection_time,
            'error_count': self.error_count
        }
