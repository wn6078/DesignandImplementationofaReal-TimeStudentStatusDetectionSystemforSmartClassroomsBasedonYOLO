# -*- coding: utf-8 -*-
"""
分析控制器

协调各核心模块的工作流程，管理分析会话的生命周期。
"""

import time
import uuid
from typing import Dict, List, Optional, Any
from pathlib import Path

from core.video_input import VideoInputModule
from core.detection import DetectionModule
from core.tracking import TrackingModule
from business.analysis import AnalysisModule
from business.alert import AlertModule
from utils.visualization import VisualizationModule
from data.persistence import DataPersistenceModule
from utils.log_manager import LogManager
from utils.exceptions import AnalysisSystemException


class AnalysisController:
    """
    分析控制器 - 核心业务逻辑协调器
    
    集成所有核心模块，协调完整的分析处理流程，管理会话生命周期。
    
    Attributes:
        video_input: 视频输入模块
        detector: 检测模块
        tracker: 跟踪模块
        analyzer: 分析模块
        alert_manager: 告警模块
        visualizer: 可视化模块
        data_manager: 数据持久化模块
        is_running: 是否正在运行
        is_paused: 是否已暂停
        session_id: 当前会话ID
        frame_count: 帧计数
        start_time: 开始时间
        config: 配置字典
        logger: 日志记录器
    """
    
    def __init__(self):
        """初始化分析控制器"""
        self.video_input: Optional[VideoInputModule] = None
        self.detector: Optional[DetectionModule] = None
        self.tracker: Optional[TrackingModule] = None
        self.analyzer: Optional[AnalysisModule] = None
        self.alert_manager: Optional[AlertModule] = None
        self.visualizer: Optional[VisualizationModule] = None
        self.data_manager: Optional[DataPersistenceModule] = None
        self.behavior_detector = None  # 行为变化检测器
        
        self.is_running = False
        self.is_paused = False
        self.session_id: Optional[str] = None
        self.frame_count = 0
        self.start_time = 0.0
        self.config: Dict[str, Any] = {}
        
        # 无检测模式标志
        self._detection_available = False
        
        self.logger = LogManager.setup_logger('AnalysisController', 'logs/app.log')
        
        # 视频源信息
        self._video_source: Optional[str] = None
        self._source_type: Optional[str] = None
    
    @property
    def detection_available(self) -> bool:
        """检测模块是否可用"""
        return self._detection_available
    
    def initialize(self, config: dict) -> bool:
        """
        初始化系统
        
        根据配置初始化所有模块，包括加载检测模型和初始化跟踪器。
        
        Args:
            config: 配置字典，包含以下键：
                - detection: 检测模块配置
                    - model_path: 模型路径
                    - device: 运行设备 ('cuda' 或 'cpu')
                    - confidence_threshold: 置信度阈值
                    - nms_threshold: NMS阈值
                - tracking: 跟踪模块配置
                    - track_thresh: 跟踪阈值
                    - track_buffer: 跟踪缓冲
                    - match_thresh: 匹配阈值
                    - frame_rate: 帧率
                - database: 数据库配置
                    - db_path: 数据库路径
        
        Returns:
            初始化是否成功
        """
        try:
            self.logger.info("开始初始化分析控制器...")
            self.config = config
            
            # 初始化视频输入模块
            self.video_input = VideoInputModule()
            self.logger.info("视频输入模块初始化成功")
            
            # 初始化检测模块
            detection_config = config.get('detection', {})
            model_path = detection_config.get('model_path')
            device = detection_config.get('device', 'cuda')
            
            # 禁用缓存以确保每帧都进行实际检测
            self.detector = DetectionModule(model_path=model_path, device=device, enable_cache=False)
            
            # 设置检测参数
            if 'confidence_threshold' in detection_config:
                self.detector.set_confidence_threshold(detection_config['confidence_threshold'])
            if 'nms_threshold' in detection_config:
                self.detector.set_nms_threshold(detection_config['nms_threshold'])
            
            # 从配置读取并设置类别映射
            class_mapping_config = detection_config.get('class_mapping', {})
            if class_mapping_config:
                from core.behavior_state import BehaviorState
                class_mapping = {}
                for class_id, state_name in class_mapping_config.items():
                    class_id = int(class_id)
                    try:
                        behavior_state = BehaviorState[state_name]
                        class_mapping[class_id] = behavior_state
                    except KeyError:
                        self.logger.warning(f"未知的行为状态名称: {state_name}，跳过")
                        continue
                if class_mapping:
                    self.detector.set_class_mapping(class_mapping)
                    self.logger.info(f"已从配置加载类别映射: {len(class_mapping)}个类别")
            
            # 检查检测模块是否可用
            self._detection_available = self.detector.is_available
            if self._detection_available:
                self.logger.info("检测模块初始化成功")
            else:
                self.logger.warning(f"检测模块不可用: {self.detector.error_message}")
                self.logger.info("系统将以无检测模式运行，仅显示原始视频")
            
            # 初始化跟踪模块
            tracking_config = config.get('tracking', {})
            self.tracker = TrackingModule(
                track_thresh=tracking_config.get('track_thresh', 0.5),
                track_buffer=tracking_config.get('track_buffer', 30),
                match_thresh=tracking_config.get('match_thresh', 0.8),
                frame_rate=tracking_config.get('frame_rate', 30)
            )
            self.logger.info("跟踪模块初始化成功")
            
            # 初始化分析模块
            self.analyzer = AnalysisModule()
            # 设置帧率
            if 'frame_rate' in tracking_config:
                self.analyzer.set_frame_rate(tracking_config['frame_rate'])
            self.logger.info("分析模块初始化成功")
            
            # 初始化告警模块
            self.alert_manager = AlertModule()
            
            # 从配置加载告警规则
            alert_config = config.get('alert', {})
            if alert_config.get('enabled', True):
                rules_config = alert_config.get('rules', [])
                for rule_cfg in rules_config:
                    if not rule_cfg.get('enabled', True):
                        continue
                    
                    rule_id = rule_cfg.get('rule_id')
                    rule_type = rule_cfg.get('rule_type')
                    description = rule_cfg.get('description', '')
                    condition_cfg = rule_cfg.get('condition', {})
                    
                    # 转换条件配置
                    condition = {}
                    if rule_type == 'individual':
                        # 个体告警：需要behavior_state和duration
                        behavior_state_name = condition_cfg.get('behavior_state')
                        if behavior_state_name:
                            from core.behavior_state import BehaviorState
                            try:
                                behavior_state = BehaviorState[behavior_state_name]
                                condition['behavior_state'] = behavior_state.value
                                condition['duration'] = condition_cfg.get('duration_threshold', 30)
                                condition['severity'] = condition_cfg.get('severity', 'medium')
                            except KeyError:
                                self.logger.warning(f"未知的行为状态: {behavior_state_name}，跳过规则 {rule_id}")
                                continue
                    elif rule_type == 'class':
                        # 班级告警：需要metric、threshold、comparison等
                        condition['metric'] = 'current_attention_rate'
                        condition['threshold'] = condition_cfg.get('attention_rate_threshold', 0.5)
                        condition['duration'] = condition_cfg.get('duration_threshold', 300)
                        condition['comparison'] = 'less_than'
                        condition['severity'] = condition_cfg.get('severity', 'high')
                    
                    # 创建并添加规则
                    from business.alert import AlertRule
                    rule = AlertRule(
                        rule_id=rule_id,
                        rule_type=rule_type,
                        condition=condition,
                        enabled=True,
                        description=description
                    )
                    self.alert_manager.add_rule(rule)
                    self.logger.info(f"已加载告警规则: {rule_id} - {description}")
            
            self.logger.info("告警模块初始化成功")
            
            # 初始化可视化模块
            self.visualizer = VisualizationModule()
            self.logger.info("可视化模块初始化成功")
            
            # 初始化数据持久化模块
            database_config = config.get('database', {})
            db_path = database_config.get('db_path', 'data/classroom_analysis.db')
            self.data_manager = DataPersistenceModule(db_path=db_path)
            self.data_manager.connect()
            self.data_manager.init_database()
            self.logger.info("数据持久化模块初始化成功")
            
            # 初始化行为变化检测器
            detection_config = config.get('behavior_detection', {})
            if detection_config or self._detection_available:
                try:
                    from business.behavior_change_detector import BehaviorChangeDetector
                    self.behavior_detector = BehaviorChangeDetector(
                        analyzer=self.analyzer,
                        data_manager=self.data_manager,
                        config=detection_config if detection_config else None
                    )
                    self.logger.info("行为变化检测器初始化成功")
                except Exception as e:
                    self.logger.warning(f"行为变化检测器初始化失败: {str(e)}")
                    self.behavior_detector = None
            
            self.logger.info("分析控制器初始化完成")
            return True
            
        except Exception as e:
            self.logger.error(f"初始化失败: {str(e)}")
            return False
    
    def start_analysis(self, video_source: str, source_type: str = 'camera') -> bool:
        """
        开始分析
        
        打开视频源并开始分析会话。
        
        Args:
            video_source: 视频源路径或设备ID
                - 摄像头: 设备ID (如 '0', '1')
                - 视频文件: 文件路径
            source_type: 源类型 ('camera' 或 'file')
        
        Returns:
            是否成功开始分析
        """
        if self.is_running:
            self.logger.warning("分析已在运行中")
            return False
        
        try:
            self.logger.info(f"开始分析: source={video_source}, type={source_type}")
            
            # 打开视频源
            if source_type == 'camera':
                camera_id = int(video_source)
                success = self.video_input.open_camera(camera_id)
            elif source_type == 'file':
                success = self.video_input.open_video_file(video_source)
            else:
                self.logger.error(f"不支持的源类型: {source_type}")
                return False
            
            if not success:
                self.logger.error("打开视频源失败")
                return False
            
            # 重置所有模块状态
            self.tracker.reset()
            self.analyzer.reset()
            self.alert_manager.reset()
            
            # 创建新会话
            self.session_id = str(uuid.uuid4())
            self.frame_count = 0
            self.start_time = time.time()
            self.is_running = True
            self.is_paused = False
            
            # 保存视频源信息
            self._video_source = video_source
            self._source_type = source_type
            
            # 启动行为变化检测
            if self.behavior_detector:
                try:
                    self.behavior_detector.start_detection()
                    self.logger.info("行为变化检测已启动")
                except Exception as e:
                    self.logger.warning(f"启动行为变化检测失败: {str(e)}")
            
            self.logger.info(f"分析会话已开始: session_id={self.session_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"开始分析失败: {str(e)}")
            return False
    
    def stop_analysis(self):
        """
        停止分析
        
        停止当前分析会话，释放视频资源。
        """
        if not self.is_running:
            self.logger.warning("分析未在运行")
            return
        
        try:
            self.logger.info("停止分析...")
            
            # 停止行为变化检测
            if self.behavior_detector:
                try:
                    self.behavior_detector.stop_detection()
                    self.logger.info("行为变化检测已停止")
                except Exception as e:
                    self.logger.warning(f"停止行为变化检测失败: {str(e)}")
            
            # 停止运行标志
            self.is_running = False
            self.is_paused = False
            
            # 释放视频资源
            if self.video_input:
                self.video_input.release()
            
            self.logger.info(f"分析会话已停止: session_id={self.session_id}")
            
        except Exception as e:
            self.logger.error(f"停止分析失败: {str(e)}")
    
    def pause_analysis(self):
        """
        暂停分析
        
        暂停当前分析会话，但不释放资源。
        """
        if not self.is_running:
            self.logger.warning("分析未在运行")
            return
        
        if self.is_paused:
            self.logger.warning("分析已暂停")
            return
        
        self.is_paused = True
        self.logger.info("分析已暂停")
    
    def resume_analysis(self):
        """
        恢复分析
        
        恢复已暂停的分析会话。
        """
        if not self.is_running:
            self.logger.warning("分析未在运行")
            return
        
        if not self.is_paused:
            self.logger.warning("分析未暂停")
            return
        
        self.is_paused = False
        self.logger.info("分析已恢复")
    
    def process_frame(self) -> dict:
        """
        处理单帧 - 核心处理流程
        
        执行完整的处理流程：
        1. 读取帧
        2. 目标检测（如果检测模块可用）
        3. 目标跟踪（如果检测模块可用）
        4. 更新分析数据（如果检测模块可用）
        5. 检查告警（如果检测模块可用）
        6. 可视化（或显示原始帧）
        
        Returns:
            处理结果字典，包含以下键：
                - status: 处理状态 ('success', 'paused', 'no_frame', 'error')
                - frame: 可视化后的帧（如果成功）
                - tracks: 跟踪结果列表
                - student_count: 学生数量
                - class_stats: 班级统计
                - alerts: 新触发的告警列表
                - timestamp: 当前时间戳
                - frame_count: 帧计数
                - detection_mode: 检测模式 ('detection' 或 'no_detection')
        """
        result = {
            'status': 'error',
            'frame': None,
            'tracks': [],
            'student_count': 0,
            'class_stats': {},
            'alerts': [],
            'timestamp': 0.0,
            'frame_count': self.frame_count,
            'detection_mode': 'detection' if self._detection_available else 'no_detection'
        }
        
        # 检查是否正在运行
        if not self.is_running:
            result['status'] = 'not_running'
            return result
        
        # 检查是否暂停
        if self.is_paused:
            result['status'] = 'paused'
            return result
        
        try:
            # 1. 读取帧
            success, frame = self.video_input.read_frame()
            if not success or frame is None:
                result['status'] = 'no_frame'
                self.logger.debug("无法读取帧")
                return result
            
            self.frame_count += 1
            current_time = time.time()
            timestamp = current_time - self.start_time
            result['timestamp'] = timestamp
            result['frame_count'] = self.frame_count
            
            # 检测模块可用时执行完整流程
            if self._detection_available:
                # 2. 目标检测
                detections = self.detector.detect(frame)
                
                # 3. 目标跟踪
                tracks = self.tracker.update(detections, frame)
                result['tracks'] = tracks
                result['student_count'] = len(tracks)
                
                # 4. 更新分析数据
                self.analyzer.update_tracking_data(tracks, timestamp)
                
                # 5. 获取班级统计
                class_stats = self.analyzer.get_class_statistics()
                result['class_stats'] = class_stats
                
                # 6. 检查告警
                student_data = self.analyzer.student_tracks
                alerts = self.alert_manager.check_alerts(student_data, class_stats, current_time)
                result['alerts'] = alerts
                
                # 7. 可视化
                visualized_frame = self.visualizer.draw_detections(frame, tracks)
                result['frame'] = visualized_frame
            else:
                # 无检测模式：直接显示原始帧
                result['frame'] = frame
                result['tracks'] = []
                result['student_count'] = 0
                result['class_stats'] = {
                    'total_students': 0,
                    'current_attention_rate': 0.0,
                    'current_state_counts': {}
                }
            
            result['status'] = 'success'
            
            # 定期记录日志
            if self.frame_count % 100 == 0:
                if self._detection_available:
                    self.logger.info(f"已处理 {self.frame_count} 帧, "
                                   f"当前学生数: {len(result['tracks'])}, "
                                   f"专注率: {result['class_stats'].get('current_attention_rate', 0):.2%}")
                else:
                    self.logger.info(f"已处理 {self.frame_count} 帧 (无检测模式)")
            
            return result
            
        except Exception as e:
            self.logger.error(f"处理帧失败: {str(e)}")
            result['status'] = 'error'
            result['error'] = str(e)
            return result
    
    def get_current_statistics(self) -> dict:
        """
        获取当前统计数据
        
        Returns:
            统计数据字典，包含班级统计和所有学生统计
        """
        if not self.analyzer:
            return {}
        
        try:
            statistics = {
                'session_id': self.session_id,
                'frame_count': self.frame_count,
                'elapsed_time': time.time() - self.start_time if self.start_time > 0 else 0,
                'class_statistics': self.analyzer.get_class_statistics(),
                'student_statistics': []
            }
            
            # 获取所有学生的统计
            for track_id in self.analyzer.get_student_ids():
                student_stats = self.analyzer.get_student_statistics(track_id)
                if student_stats:
                    statistics['student_statistics'].append(student_stats)
            
            return statistics
            
        except Exception as e:
            self.logger.error(f"获取统计数据失败: {str(e)}")
            return {}
    
    def save_session(self):
        """
        保存当前会话
        
        将当前会话的所有数据保存到数据库。
        """
        if not self.session_id:
            self.logger.warning("没有活跃的会话可保存")
            return
        
        try:
            self.logger.info(f"保存会话: {self.session_id}")
            
            # 准备会话数据
            end_time = time.time()
            session_data = {
                'session_id': self.session_id,
                'video_source': self._video_source or '',
                'source_type': self._source_type or '',
                'start_time': self.start_time,
                'end_time': end_time,
                'duration': end_time - self.start_time,
                'total_students': len(self.analyzer.student_tracks)
            }
            
            # 保存会话
            self.data_manager.save_session(session_data)
            
            # 保存跟踪数据
            tracking_data = {}
            for track_id, student_data in self.analyzer.student_tracks.items():
                tracking_data[track_id] = {
                    'first_seen_time': student_data.first_seen_time,
                    'last_seen_time': student_data.last_seen_time,
                    'total_duration': student_data.total_duration
                }
            self.data_manager.save_tracking_data(self.session_id, tracking_data)
            
            # 保存行为记录
            all_records = []
            for track_id, student_data in self.analyzer.student_tracks.items():
                for record in student_data.behavior_history:
                    # 为记录附加track_id
                    record.track_id = track_id
                    all_records.append(record)
            if all_records:
                self.data_manager.save_behavior_records(self.session_id, all_records)
            
            # 保存统计数据
            statistics = {}
            for track_id in self.analyzer.get_student_ids():
                student_stats = self.analyzer.get_student_statistics(track_id)
                if student_stats:
                    statistics[track_id] = student_stats
            self.data_manager.save_statistics(self.session_id, statistics)
            
            self.logger.info(f"会话保存成功: {self.session_id}")
            
        except Exception as e:
            self.logger.error(f"保存会话失败: {str(e)}")
    
    def export_report(self, output_path: str, format: str = 'excel') -> bool:
        """
        导出报告
        
        将当前会话数据导出为报告文件。
        
        Args:
            output_path: 输出文件路径或目录路径
            format: 导出格式 ('excel' 或 'csv')
        
        Returns:
            导出是否成功
        """
        if not self.session_id:
            self.logger.warning("没有活跃的会话可导出")
            return False
        
        try:
            self.logger.info(f"导出报告: format={format}, path={output_path}")
            
            # 确保会话已保存
            self.save_session()
            
            # 根据格式导出
            if format == 'excel':
                success = self.data_manager.export_to_excel(self.session_id, output_path)
            elif format == 'csv':
                success = self.data_manager.export_to_csv(self.session_id, output_path)
            else:
                self.logger.error(f"不支持的导出格式: {format}")
                return False
            
            if success:
                self.logger.info(f"报告导出成功: {output_path}")
            else:
                self.logger.error("报告导出失败")
            
            return success
            
        except Exception as e:
            self.logger.error(f"导出报告失败: {str(e)}")
            return False
    
    def get_behavior_changes(self, track_id: Optional[int] = None, minutes: int = 5) -> list:
        """
        获取行为变化记录
        
        Args:
            track_id: 学生跟踪ID（可选）
            minutes: 最近N分钟（默认5分钟）
        
        Returns:
            行为变化记录列表
        """
        if not self.behavior_detector:
            return []
        
        try:
            if track_id is not None:
                # 获取特定学生的变化历史
                return self.behavior_detector.get_change_history(track_id)
            else:
                # 获取最近N分钟的所有变化
                return self.behavior_detector.get_recent_changes(minutes)
        except Exception as e:
            self.logger.error(f"获取行为变化记录失败: {str(e)}")
            return []
    
    def get_detection_statistics(self) -> dict:
        """
        获取检测统计信息
        
        Returns:
            统计信息字典
        """
        if not self.behavior_detector:
            return {
                'is_running': False,
                'message': '行为变化检测器未初始化'
            }
        
        try:
            return self.behavior_detector.get_statistics()
        except Exception as e:
            self.logger.error(f"获取检测统计信息失败: {str(e)}")
            return {
                'is_running': False,
                'error': str(e)
            }
    
    def cleanup(self):
        """
        清理资源
        
        释放所有资源，关闭数据库连接。
        """
        try:
            # 停止分析
            if self.is_running:
                self.stop_analysis()
            
            # 关闭数据库连接
            if self.data_manager:
                self.data_manager.close()
            
            self.logger.info("资源清理完成")
            
        except Exception as e:
            self.logger.error(f"清理资源失败: {str(e)}")
