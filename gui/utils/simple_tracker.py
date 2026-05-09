"""
简单的目标跟踪器

使用IoU匹配实现简单的多目标跟踪，为检测结果分配跟踪ID。
"""

import numpy as np
from typing import List, Tuple
from core.detection_result import DetectionResult


class SimpleTracker:
    """简单的目标跟踪器
    
    使用IoU（交并比）匹配来跟踪目标，为每个检测到的目标分配唯一的跟踪ID。
    """
    
    def __init__(self, iou_threshold: float = 0.3, max_age: int = 30):
        """初始化跟踪器
        
        Args:
            iou_threshold: IoU阈值，用于判断是否为同一目标
            max_age: 目标消失多少帧后删除
        """
        self.iou_threshold = iou_threshold
        self.max_age = max_age
        
        # 跟踪状态
        self.tracks = {}  # {track_id: {'bbox': [x1,y1,x2,y2], 'age': int}}
        self.next_id = 0
        
    def update(self, detections: List[DetectionResult]) -> List[DetectionResult]:
        """更新跟踪器并分配跟踪ID
        
        Args:
            detections: 检测结果列表
            
        Returns:
            带有跟踪ID的检测结果列表
        """
        if not detections:
            # 增加所有跟踪的年龄
            self._age_tracks()
            return []
        
        # 提取检测框
        det_boxes = np.array([det.bbox for det in detections])
        
        if not self.tracks:
            # 如果没有现有跟踪，为所有检测创建新跟踪
            for i, det in enumerate(detections):
                det.track_id = self.next_id
                self.tracks[self.next_id] = {
                    'bbox': det.bbox,
                    'age': 0
                }
                self.next_id += 1
            return detections
        
        # 提取现有跟踪的框
        track_ids = list(self.tracks.keys())
        track_boxes = np.array([self.tracks[tid]['bbox'] for tid in track_ids])
        
        # 计算IoU矩阵
        iou_matrix = self._compute_iou_matrix(det_boxes, track_boxes)
        
        # 匹配检测和跟踪
        matched_indices = []
        unmatched_detections = list(range(len(detections)))
        unmatched_tracks = list(range(len(track_ids)))
        
        # 贪心匹配
        while iou_matrix.size > 0:
            # 找到最大IoU
            max_iou_idx = np.unravel_index(np.argmax(iou_matrix), iou_matrix.shape)
            max_iou = iou_matrix[max_iou_idx]
            
            if max_iou < self.iou_threshold:
                break
            
            det_idx, track_idx = max_iou_idx
            matched_indices.append((det_idx, track_idx))
            
            # 从未匹配列表中移除
            if det_idx in unmatched_detections:
                unmatched_detections.remove(det_idx)
            if track_idx in unmatched_tracks:
                unmatched_tracks.remove(track_idx)
            
            # 将该行和列设为0，避免重复匹配
            iou_matrix[det_idx, :] = 0
            iou_matrix[:, track_idx] = 0
        
        # 更新匹配的跟踪
        for det_idx, track_idx in matched_indices:
            track_id = track_ids[track_idx]
            detections[det_idx].track_id = track_id
            self.tracks[track_id] = {
                'bbox': detections[det_idx].bbox,
                'age': 0
            }
        
        # 为未匹配的检测创建新跟踪
        for det_idx in unmatched_detections:
            detections[det_idx].track_id = self.next_id
            self.tracks[self.next_id] = {
                'bbox': detections[det_idx].bbox,
                'age': 0
            }
            self.next_id += 1
        
        # 增加未匹配跟踪的年龄
        for track_idx in unmatched_tracks:
            track_id = track_ids[track_idx]
            self.tracks[track_id]['age'] += 1
        
        # 删除过老的跟踪
        self._remove_old_tracks()
        
        return detections
    
    def _compute_iou_matrix(self, boxes1: np.ndarray, boxes2: np.ndarray) -> np.ndarray:
        """计算两组框之间的IoU矩阵
        
        Args:
            boxes1: 第一组框 (N, 4)
            boxes2: 第二组框 (M, 4)
            
        Returns:
            IoU矩阵 (N, M)
        """
        # 计算交集
        x1_max = np.maximum(boxes1[:, 0:1], boxes2[:, 0:1].T)
        y1_max = np.maximum(boxes1[:, 1:2], boxes2[:, 1:2].T)
        x2_min = np.minimum(boxes1[:, 2:3], boxes2[:, 2:3].T)
        y2_min = np.minimum(boxes1[:, 3:4], boxes2[:, 3:4].T)
        
        intersection_w = np.maximum(0, x2_min - x1_max)
        intersection_h = np.maximum(0, y2_min - y1_max)
        intersection = intersection_w * intersection_h
        
        # 计算并集
        area1 = (boxes1[:, 2] - boxes1[:, 0]) * (boxes1[:, 3] - boxes1[:, 1])
        area2 = (boxes2[:, 2] - boxes2[:, 0]) * (boxes2[:, 3] - boxes2[:, 1])
        union = area1[:, np.newaxis] + area2[np.newaxis, :] - intersection
        
        # 计算IoU
        iou = intersection / (union + 1e-6)
        
        return iou
    
    def _age_tracks(self):
        """增加所有跟踪的年龄"""
        for track_id in list(self.tracks.keys()):
            self.tracks[track_id]['age'] += 1
        
        self._remove_old_tracks()
    
    def _remove_old_tracks(self):
        """删除过老的跟踪"""
        to_remove = []
        for track_id, track_info in self.tracks.items():
            if track_info['age'] > self.max_age:
                to_remove.append(track_id)
        
        for track_id in to_remove:
            del self.tracks[track_id]
    
    def reset(self):
        """重置跟踪器"""
        self.tracks = {}
        self.next_id = 0
