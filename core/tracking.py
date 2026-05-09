# -*- coding: utf-8 -*-
"""
跟踪模块

基于ByteTrack算法实现目标跟踪，为检测到的学生分配唯一Track ID。
"""

import sys
import traceback
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

from core.detection_result import DetectionResult
from core.track_result import TrackResult
from core.behavior_state import BehaviorState
from utils.log_manager import LogManager


def check_dependencies() -> Tuple[bool, List[str]]:
    """
    检查ByteTrack所需的依赖包
    
    Returns:
        (是否所有依赖都已安装, 缺失的依赖列表)
    """
    required_packages = ['numpy', 'scipy', 'lap']
    missing_packages = []
    
    for pkg in required_packages:
        try:
            __import__(pkg)
        except ImportError:
            missing_packages.append(pkg)
    
    return len(missing_packages) == 0, missing_packages


def import_bytetrack() -> Tuple[bool, Optional[type], Optional[type], Optional[str]]:
    """
    安全导入ByteTrack模块
    
    Returns:
        (导入是否成功, BYTETracker类, STrack类, 错误详情)
    """
    try:
        # 1. 检查依赖包
        deps_ok, missing_deps = check_dependencies()
        if not deps_ok:
            error_msg = f"缺少依赖包: {', '.join(missing_deps)}\n"
            error_msg += f"安装命令: pip install {' '.join(missing_deps)}"
            return False, None, None, error_msg
        
        # 2. 使用pathlib.Path解析路径（支持中文路径和特殊字符）
        current_file = Path(__file__).resolve()
        project_root = current_file.parent.parent
        bytetrack_path = project_root / "跟踪模块" / "ByteTrack-main"
        
        # 3. 检查路径是否存在
        if not bytetrack_path.exists():
            error_msg = f"ByteTrack路径不存在: {bytetrack_path}\n"
            error_msg += "修复建议: 请确保ByteTrack已正确安装到指定路径"
            return False, None, None, error_msg
        
        # 4. 添加到系统路径（使用绝对路径）
        bytetrack_str = str(bytetrack_path.resolve())
        if bytetrack_str not in sys.path:
            sys.path.insert(0, bytetrack_str)
        
        # 5. 导入模块
        from yolox.tracker.byte_tracker import BYTETracker, STrack
        
        return True, BYTETracker, STrack, None
        
    except ImportError as e:
        error_msg = f"ByteTrack模块导入失败: {str(e)}\n"
        error_msg += f"堆栈跟踪:\n{traceback.format_exc()}\n"
        error_msg += "修复建议: 请检查ByteTrack是否正确安装，或查看日志了解详细错误"
        return False, None, None, error_msg
    except Exception as e:
        error_msg = f"导入ByteTrack时发生未知错误: {str(e)}\n"
        error_msg += f"堆栈跟踪:\n{traceback.format_exc()}"
        return False, None, None, error_msg


# 尝试导入ByteTrack
BYTETRACK_AVAILABLE, BYTETracker, STrack, IMPORT_ERROR = import_bytetrack()

# 创建临时日志记录器用于导入阶段的日志
_temp_logger = LogManager.setup_logger('ByteTrackImport', 'logs/tracking.log')

if BYTETRACK_AVAILABLE:
    _temp_logger.info("ByteTrack导入成功")
else:
    _temp_logger.error(f"ByteTrack导入失败，将使用SimpleTracker作为备选方案")
    _temp_logger.error(f"错误详情:\n{IMPORT_ERROR}")
    _temp_logger.warning("系统将回退到SimpleTracker，跟踪质量可能下降")


@dataclass
class TrackerArgs:
    """ByteTrack跟踪器参数"""
    track_thresh: float = 0.5      # 跟踪阈值
    track_buffer: int = 30         # 跟踪缓冲帧数
    match_thresh: float = 0.8      # 匹配阈值
    mot20: bool = False            # 是否使用MOT20数据集设置


class SimpleTrack:
    """简化的跟踪对象（当ByteTrack不可用时使用）"""
    _id_counter = 0
    
    def __init__(self, bbox, score):
        SimpleTrack._id_counter += 1
        self.track_id = SimpleTrack._id_counter
        self.bbox = bbox  # [x1, y1, x2, y2]
        self.score = score
        self.is_activated = True
        self.age = 0
        self.time_since_update = 0
    
    @property
    def tlbr(self):
        """返回边界框 [x1, y1, x2, y2]"""
        return self.bbox
    
    def update(self, bbox, score):
        """更新跟踪"""
        self.bbox = bbox
        self.score = score
        self.time_since_update = 0
        self.age += 1


class SimpleTracker:
    """简化的跟踪器（当ByteTrack不可用时使用）"""
    
    def __init__(self, args, frame_rate=30):
        self.tracks: List[SimpleTrack] = []
        self.args = args
        self.frame_rate = frame_rate
        self.max_age = args.track_buffer
    
    def update(self, detections, img_info, img_size):
        """
        更新跟踪
        
        Args:
            detections: numpy数组 [x1, y1, x2, y2, score]
            img_info: 图像信息 (height, width)
            img_size: 图像尺寸 (height, width)
        
        Returns:
            活跃的跟踪列表
        """
        if len(detections) == 0:
            # 更新现有跟踪的时间
            for track in self.tracks:
                track.time_since_update += 1
            # 移除过期的跟踪
            self.tracks = [t for t in self.tracks if t.time_since_update < self.max_age]
            return self.tracks
        
        # 简单的IoU匹配
        matched_tracks = []
        unmatched_detections = list(range(len(detections)))
        
        for track in self.tracks:
            best_iou = 0
            best_det_idx = -1
            
            for det_idx in unmatched_detections:
                det_bbox = detections[det_idx][:4]
                iou = self._calculate_iou(track.bbox, det_bbox)
                
                if iou > best_iou and iou > self.args.match_thresh:
                    best_iou = iou
                    best_det_idx = det_idx
            
            if best_det_idx >= 0:
                # 匹配成功，更新跟踪
                det = detections[best_det_idx]
                track.update(det[:4], det[4])
                matched_tracks.append(track)
                unmatched_detections.remove(best_det_idx)
            else:
                # 未匹配，增加时间
                track.time_since_update += 1
                if track.time_since_update < self.max_age:
                    matched_tracks.append(track)
        
        # 为未匹配的检测创建新跟踪
        for det_idx in unmatched_detections:
            det = detections[det_idx]
            if det[4] > self.args.track_thresh:
                new_track = SimpleTrack(det[:4], det[4])
                matched_tracks.append(new_track)
        
        self.tracks = matched_tracks
        return self.tracks
    
    def _calculate_iou(self, bbox1, bbox2):
        """计算两个边界框的IoU"""
        x1_min, y1_min, x1_max, y1_max = bbox1
        x2_min, y2_min, x2_max, y2_max = bbox2
        
        # 计算交集
        inter_x_min = max(x1_min, x2_min)
        inter_y_min = max(y1_min, y2_min)
        inter_x_max = min(x1_max, x2_max)
        inter_y_max = min(y1_max, y2_max)
        
        if inter_x_max < inter_x_min or inter_y_max < inter_y_min:
            return 0.0
        
        inter_area = (inter_x_max - inter_x_min) * (inter_y_max - inter_y_min)
        
        # 计算并集
        bbox1_area = (x1_max - x1_min) * (y1_max - y1_min)
        bbox2_area = (x2_max - x2_min) * (y2_max - y2_min)
        union_area = bbox1_area + bbox2_area - inter_area
        
        if union_area == 0:
            return 0.0
        
        return inter_area / union_area


class TrackingModule:
    """
    跟踪模块 - 基于ByteTrack
    
    为检测到的学生目标分配唯一的跟踪ID，处理目标遮挡和重新出现的情况。
    """
    
    def __init__(self, 
                 track_thresh: float = 0.5,
                 track_buffer: int = 30,
                 match_thresh: float = 0.8,
                 frame_rate: int = 30):
        """
        初始化跟踪模块
        
        Args:
            track_thresh: 跟踪阈值，低于此阈值的检测结果不会被跟踪
            track_buffer: 跟踪缓冲帧数，目标消失后保留的帧数
            match_thresh: 匹配阈值，用于关联检测和跟踪
            frame_rate: 视频帧率
        """
        self.tracker = None
        self.track_thresh = track_thresh
        self.track_buffer = track_buffer
        self.match_thresh = match_thresh
        self.frame_rate = frame_rate
        self.frame_id = 0
        
        # 存储检测结果的行为状态映射 {detection_index: behavior_state}
        self.detection_behavior_map: Dict[int, BehaviorState] = {}
        
        # 存储跟踪ID到行为状态的映射 {track_id: behavior_state}
        self.track_behavior_map: Dict[int, BehaviorState] = {}
        
        # 当前活跃的跟踪结果
        self.active_tracks: List[TrackResult] = []
        
        # 日志管理器
        self.logger = LogManager.setup_logger('TrackingModule', 'logs/tracking.log')
        
        # 初始化跟踪器
        self.init_tracker()
    
    def init_tracker(self):
        """初始化ByteTrack跟踪器"""
        try:
            args = TrackerArgs(
                track_thresh=self.track_thresh,
                track_buffer=self.track_buffer,
                match_thresh=self.match_thresh
            )
            
            if BYTETRACK_AVAILABLE:
                self.tracker = BYTETracker(args, frame_rate=self.frame_rate)
                self.logger.info(f"ByteTrack跟踪器初始化成功 - track_thresh={self.track_thresh}, "
                               f"track_buffer={self.track_buffer}, match_thresh={self.match_thresh}")
            else:
                self.tracker = SimpleTracker(args, frame_rate=self.frame_rate)
                self.logger.warning(f"ByteTrack不可用，使用SimpleTracker作为备选方案")
                self.logger.warning(f"SimpleTracker初始化成功 - track_thresh={self.track_thresh}, "
                                  f"track_buffer={self.track_buffer}, match_thresh={self.match_thresh}")
                if IMPORT_ERROR:
                    self.logger.error(f"ByteTrack导入失败原因:\n{IMPORT_ERROR}")
            
            self.frame_id = 0
            self.detection_behavior_map.clear()
            self.track_behavior_map.clear()
            self.active_tracks.clear()
            
        except Exception as e:
            self.logger.error(f"跟踪器初始化失败: {str(e)}")
            self.logger.error(f"堆栈跟踪:\n{traceback.format_exc()}")
            raise
    
    def update(self, detections: List[DetectionResult], frame: np.ndarray) -> List[TrackResult]:
        """
        更新跟踪状态
        
        Args:
            detections: 检测结果列表
            frame: 当前帧图像
            
        Returns:
            跟踪结果列表
        """
        if self.tracker is None:
            self.logger.warning("跟踪器未初始化，返回空列表")
            return []
        
        if frame is None or frame.size == 0:
            self.logger.warning("输入帧为空，返回空列表")
            return []
        
        # 如果没有检测结果，返回空列表
        if not detections:
            self.logger.debug(f"帧 {self.frame_id}: 无检测结果")
            self.active_tracks = []
            return []
        
        try:
            # 保存检测结果的行为状态（用于后续匹配）
            detection_behaviors = {i: det.behavior_state for i, det in enumerate(detections)}
            
            # 转换检测结果为ByteTrack格式
            bytetrack_detections = self._convert_detections_to_bytetrack_format(detections)
            
            # 获取帧尺寸
            frame_shape = frame.shape[:2]  # (height, width)
            
            # 调用ByteTrack更新
            img_info = (frame_shape[0], frame_shape[1])
            img_size = (frame_shape[0], frame_shape[1])
            
            online_tracks = self.tracker.update(bytetrack_detections, img_info, img_size)
            
            # 转换为TrackResult（传入检测结果用于行为状态匹配）
            track_results = self._convert_tracks_to_result(online_tracks, frame_shape, detections)
            
            # 更新活跃跟踪列表
            self.active_tracks = track_results
            
            self.logger.debug(f"帧 {self.frame_id}: 检测 {len(detections)} 个目标, "
                            f"跟踪 {len(track_results)} 个目标")
            
            return track_results
            
        except Exception as e:
            self.logger.error(f"跟踪更新失败: {str(e)}")
            return []
    
    def reset(self):
        """重置跟踪器状态"""
        try:
            self.init_tracker()
            self.logger.info("跟踪器已重置")
        except Exception as e:
            self.logger.error(f"跟踪器重置失败: {str(e)}")
    
    def get_active_tracks(self) -> List[TrackResult]:
        """
        获取当前活跃的跟踪目标
        
        Returns:
            当前活跃的跟踪结果列表
        """
        return self.active_tracks.copy()
    
    def get_track_count(self) -> int:
        """
        获取当前跟踪目标数量
        
        Returns:
            当前跟踪目标数量
        """
        return len(self.active_tracks)
    
    def _convert_detections_to_bytetrack_format(self, 
                                                 detections: List[DetectionResult]) -> np.ndarray:
        """
        将检测结果转换为ByteTrack输入格式
        
        ByteTrack期望的输入格式: [x1, y1, x2, y2, score] 或 [x1, y1, x2, y2, score, class_id]
        
        Args:
            detections: 检测结果列表
            
        Returns:
            numpy数组，形状为 (N, 5) 或 (N, 6)
        """
        if not detections:
            return np.empty((0, 5))
        
        # 清空行为状态映射
        self.detection_behavior_map.clear()
        
        # 构建检测数组
        det_array = []
        for idx, det in enumerate(detections):
            # 存储行为状态映射
            self.detection_behavior_map[idx] = det.behavior_state
            
            # 构建检测数组: [x1, y1, x2, y2, score]
            det_array.append([
                det.bbox[0],  # x1
                det.bbox[1],  # y1
                det.bbox[2],  # x2
                det.bbox[3],  # y2
                det.confidence  # score
            ])
        
        return np.array(det_array, dtype=np.float32)
    
    def _convert_tracks_to_result(self, tracks, frame_shape: tuple, detections: List[DetectionResult] = None) -> List[TrackResult]:
        """
        将ByteTrack输出转换为TrackResult
        
        Args:
            tracks: ByteTrack输出的跟踪列表
            frame_shape: 帧尺寸 (height, width)
            detections: 原始检测结果列表（用于匹配行为状态）
            
        Returns:
            TrackResult列表
        """
        if not tracks:
            return []
        
        track_results = []
        
        # 创建检测结果的bbox到behavior_state的映射
        detection_map = {}
        if detections:
            for det in detections:
                # 使用bbox中心点作为键
                center_x = (det.bbox[0] + det.bbox[2]) / 2
                center_y = (det.bbox[1] + det.bbox[3]) / 2
                detection_map[(center_x, center_y)] = det.behavior_state
        
        for track in tracks:
            # 获取边界框 (tlbr格式: x1, y1, x2, y2)
            tlbr = track.tlbr
            bbox = [float(tlbr[0]), float(tlbr[1]), float(tlbr[2]), float(tlbr[3])]
            
            # 确保边界框在帧范围内
            bbox[0] = max(0, min(bbox[0], frame_shape[1]))
            bbox[1] = max(0, min(bbox[1], frame_shape[0]))
            bbox[2] = max(0, min(bbox[2], frame_shape[1]))
            bbox[3] = max(0, min(bbox[3], frame_shape[0]))
            
            # 计算跟踪框的中心点
            track_center_x = (bbox[0] + bbox[2]) / 2
            track_center_y = (bbox[1] + bbox[3]) / 2
            
            # 查找最近的检测结果来获取行为状态
            behavior_state = BehaviorState.HAND_UP  # 默认状态
            min_distance = float('inf')
            
            for (det_center_x, det_center_y), det_behavior in detection_map.items():
                distance = ((track_center_x - det_center_x) ** 2 + (track_center_y - det_center_y) ** 2) ** 0.5
                if distance < min_distance:
                    min_distance = distance
                    behavior_state = det_behavior
            
            # 更新跟踪行为映射
            track_id = track.track_id
            self.track_behavior_map[track_id] = behavior_state
            
            # 创建TrackResult
            track_result = TrackResult(
                track_id=track_id,
                bbox=bbox,
                behavior_state=behavior_state,
                confidence=float(track.score),
                is_confirmed=track.is_activated
            )
            
            track_results.append(track_result)
        
        return track_results
