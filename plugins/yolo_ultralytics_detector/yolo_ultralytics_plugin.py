"""
Ultralytics YOLO检测器插件

使用Ultralytics YOLO的高级检测器插件实现。
支持所有Ultralytics YOLO版本：YOLOv8, YOLOv9, YOLOv10, YOLOv11及未来版本。

当前系统使用：YOLOv11
"""

import os
import sys
import numpy as np
import cv2
from typing import List, Dict, Any, Optional
import logging

# 添加项目根目录到路径
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir))
sys.path.insert(0, project_root)

from core.detector_plugin_base import BaseDetectorPlugin, DetectionResult
from core.plugin_manager import PluginInfo

logger = logging.getLogger(__name__)


class UltralyticsYOLODetectorPlugin(BaseDetectorPlugin):
    """Ultralytics YOLO检测器插件
    
    支持所有Ultralytics YOLO版本：
    - YOLOv8
    - YOLOv9
    - YOLOv10
    - YOLOv11 (当前使用)
    - 未来版本
    """
    
    def __init__(self):
        super().__init__()
        self.model = None
        self.device = "cpu"
        self.confidence_threshold = 0.25
        self.iou_threshold = 0.45
        self.max_detections = 300
        self.input_size = 640
        self.half_precision = False
        self.class_names = []
        
        # YOLOv8特有属性
        self._model_type = None
        self._model_task = None
        self._warmup_done = False
    
    def get_info(self) -> PluginInfo:
        """获取插件信息"""
        return PluginInfo(
            name="yolo_ultralytics_detector",
            version="3.0.0",
            description="Ultralytics YOLO检测器插件，支持YOLOv8/v9/v10/v11及未来版本",
            author="System Developer",
            dependencies=["ultralytics", "torch", "torchvision", "opencv-python"],
            min_system_version="1.0.0",
            api_version="1.0.0",
            plugin_type="detector",
            entry_point="yolo_ultralytics_plugin",
            compatibility=["1.0.0", "1.1.0", "1.2.0", "2.0.0"]
        )
    
    def _load_model(self, model_path: str, **kwargs) -> None:
        """加载YOLOv8模型"""
        try:
            # 检查模型文件是否存在
            if not os.path.exists(model_path):
                raise FileNotFoundError(f"模型文件不存在: {model_path}")
            
            # 设置配置参数
            self.confidence_threshold = kwargs.get('confidence_threshold', 0.25)
            self.iou_threshold = kwargs.get('iou_threshold', 0.45)
            self.max_detections = kwargs.get('max_detections', 300)
            self.input_size = kwargs.get('input_size', 640)
            self.device = kwargs.get('device', 'cpu')
            self.half_precision = kwargs.get('half_precision', False)
            
            # 尝试加载Ultralytics YOLO
            try:
                from ultralytics import YOLO
                
                # 加载模型
                self.model = YOLO(model_path)
                
                # 设置设备
                self.model.to(self.device)
                
                # 获取模型信息
                self._model_type = getattr(self.model.model, 'yaml', {}).get('backbone', 'unknown')
                self._model_task = getattr(self.model, 'task', 'detect')
                
                # 获取类别名称
                if hasattr(self.model, 'names'):
                    self.class_names = list(self.model.names.values())
                else:
                    self.class_names = self._get_default_class_names()
                
                # 模型预热
                self._warmup_model()
                
                self.logger.info(f"成功加载YOLOv8模型: {model_path}")
                self.logger.info(f"模型类型: {self._model_type}, 任务: {self._model_task}")
                self.logger.info(f"类别数量: {len(self.class_names)}")
                
            except ImportError:
                # 回退到基础实现
                self.logger.warning("Ultralytics未安装，回退到基础YOLO实现")
                self._load_fallback_model(model_path, **kwargs)
            
        except Exception as e:
            self.logger.error(f"加载YOLOv8模型失败: {e}")
            raise
    
    def _load_fallback_model(self, model_path: str, **kwargs) -> None:
        """回退模型加载（使用OpenCV DNN）"""
        try:
            # 使用父类的OpenCV实现
            ext = os.path.splitext(model_path)[1].lower()
            
            if ext == '.onnx':
                self.model = cv2.dnn.readNetFromONNX(model_path)
            else:
                raise ValueError(f"回退模式不支持的模型格式: {ext}")
            
            # 设置后端和目标
            self.model.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
            if self.device == 'cuda':
                self.model.setPreferableTarget(cv2.dnn.DNN_TARGET_CUDA)
            else:
                self.model.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
            
            self.class_names = self._get_default_class_names()
            self.logger.info(f"成功加载回退模型: {model_path}")
            
        except Exception as e:
            self.logger.error(f"回退模型加载失败: {e}")
            raise
    
    def _warmup_model(self) -> None:
        """模型预热"""
        try:
            if hasattr(self.model, 'predict'):
                # 创建虚拟输入进行预热
                dummy_input = np.zeros((self.input_size, self.input_size, 3), dtype=np.uint8)
                
                # 执行一次推理进行预热
                _ = self.model.predict(
                    dummy_input,
                    conf=self.confidence_threshold,
                    iou=self.iou_threshold,
                    max_det=self.max_detections,
                    verbose=False
                )
                
                self._warmup_done = True
                self.logger.info("YOLOv8模型预热完成")
            
        except Exception as e:
            self.logger.warning(f"模型预热失败: {e}")
    
    def _detect_single(self, frame: np.ndarray) -> List[DetectionResult]:
        """单帧检测"""
        if not self.validate_frame(frame):
            self.logger.warning("无效的输入帧格式")
            return []
        
        try:
            # 使用Ultralytics YOLO
            if hasattr(self.model, 'predict'):
                return self._detect_ultralytics(frame)
            else:
                # 回退到OpenCV实现
                return self._detect_opencv_fallback(frame)
                
        except Exception as e:
            self.logger.error(f"YOLOv8检测失败: {e}")
            return []
    
    def _detect_ultralytics(self, frame: np.ndarray) -> List[DetectionResult]:
        """使用Ultralytics YOLO进行检测"""
        try:
            # 执行推理
            results = self.model.predict(
                frame,
                conf=self.confidence_threshold,
                iou=self.iou_threshold,
                max_det=self.max_detections,
                verbose=False,
                half=self.half_precision
            )
            
            # 解析结果
            detections = []
            
            if results and len(results) > 0:
                result = results[0]  # 单帧结果
                
                if hasattr(result, 'boxes') and result.boxes is not None:
                    boxes = result.boxes
                    
                    # 提取检测信息
                    if hasattr(boxes, 'xyxy') and boxes.xyxy is not None:
                        xyxy = boxes.xyxy.cpu().numpy()
                        conf = boxes.conf.cpu().numpy() if hasattr(boxes, 'conf') else []
                        cls = boxes.cls.cpu().numpy() if hasattr(boxes, 'cls') else []
                        
                        for i in range(len(xyxy)):
                            x1, y1, x2, y2 = xyxy[i]
                            confidence = float(conf[i]) if i < len(conf) else 0.0
                            class_id = int(cls[i]) if i < len(cls) else 0
                            
                            class_name = (
                                self.class_names[class_id] 
                                if class_id < len(self.class_names) 
                                else f"class_{class_id}"
                            )
                            
                            detection = DetectionResult(
                                bbox=[float(x1), float(y1), float(x2), float(y2)],
                                confidence=confidence,
                                class_id=class_id,
                                class_name=class_name
                            )
                            detections.append(detection)
            
            return detections
            
        except Exception as e:
            self.logger.error(f"Ultralytics推理失败: {e}")
            return []
    
    def _detect_opencv_fallback(self, frame: np.ndarray) -> List[DetectionResult]:
        """OpenCV回退检测"""
        try:
            # 使用父类的OpenCV实现
            return super()._detect_opencv(frame)
            
        except Exception as e:
            self.logger.error(f"OpenCV回退检测失败: {e}")
            return []
    
    def detect_batch(self, frames: List[np.ndarray]) -> List[List[DetectionResult]]:
        """批量检测"""
        if not self._initialized:
            raise RuntimeError("插件未初始化")
        
        try:
            # 使用Ultralytics的批量推理
            if hasattr(self.model, 'predict') and len(frames) > 1:
                return self._detect_batch_ultralytics(frames)
            else:
                # 回退到逐帧检测
                return super().detect_batch(frames)
                
        except Exception as e:
            self.logger.error(f"YOLOv8批量检测失败: {e}")
            return [[] for _ in frames]
    
    def _detect_batch_ultralytics(self, frames: List[np.ndarray]) -> List[List[DetectionResult]]:
        """Ultralytics批量检测"""
        try:
            # 过滤有效帧
            valid_frames = []
            frame_indices = []
            
            for i, frame in enumerate(frames):
                if self.validate_frame(frame):
                    valid_frames.append(frame)
                    frame_indices.append(i)
            
            if not valid_frames:
                return [[] for _ in frames]
            
            # 批量推理
            batch_results = self.model.predict(
                valid_frames,
                conf=self.confidence_threshold,
                iou=self.iou_threshold,
                max_det=self.max_detections,
                verbose=False,
                half=self.half_precision
            )
            
            # 组织结果
            results = [[] for _ in frames]
            
            for i, result in enumerate(batch_results):
                if i < len(frame_indices):
                    frame_idx = frame_indices[i]
                    frame_detections = self._parse_ultralytics_result(result)
                    results[frame_idx] = frame_detections
            
            return results
            
        except Exception as e:
            self.logger.error(f"Ultralytics批量推理失败: {e}")
            return [[] for _ in frames]
    
    def _parse_ultralytics_result(self, result) -> List[DetectionResult]:
        """解析Ultralytics结果"""
        detections = []
        
        try:
            if hasattr(result, 'boxes') and result.boxes is not None:
                boxes = result.boxes
                
                if hasattr(boxes, 'xyxy') and boxes.xyxy is not None:
                    xyxy = boxes.xyxy.cpu().numpy()
                    conf = boxes.conf.cpu().numpy() if hasattr(boxes, 'conf') else []
                    cls = boxes.cls.cpu().numpy() if hasattr(boxes, 'cls') else []
                    
                    for i in range(len(xyxy)):
                        x1, y1, x2, y2 = xyxy[i]
                        confidence = float(conf[i]) if i < len(conf) else 0.0
                        class_id = int(cls[i]) if i < len(cls) else 0
                        
                        class_name = (
                            self.class_names[class_id] 
                            if class_id < len(self.class_names) 
                            else f"class_{class_id}"
                        )
                        
                        detection = DetectionResult(
                            bbox=[float(x1), float(y1), float(x2), float(y2)],
                            confidence=confidence,
                            class_id=class_id,
                            class_name=class_name
                        )
                        detections.append(detection)
        
        except Exception as e:
            self.logger.error(f"解析Ultralytics结果失败: {e}")
        
        return detections
    
    def _get_default_class_names(self) -> List[str]:
        """获取默认类别名称
        
        标准映射：
        - class 0: 举手 (raising_hand)
        - class 1: 阅读 (reading)
        - class 2: 写作 (writing)
        - class 3: 使用手机 (playing_phone)
        - class 4: 低头 (head_down)
        - class 5: 趴桌 (sleeping)
        """
        # 课堂行为检测类别 - 与YOLO模型训练数据一致
        # 参考: 检测模块/dataset/classroom_behavior.yaml
        return [
            "raising_hand",      # 0 - 举手
            "reading",           # 1 - 阅读
            "writing",           # 2 - 写作
            "playing_phone",     # 3 - 使用手机
            "head_down",         # 4 - 低头
            "sleeping"           # 5 - 趴桌
        ]
    
    def get_model_info(self) -> Dict[str, Any]:
        """获取模型详细信息"""
        info = {
            "model_type": self._model_type,
            "model_task": self._model_task,
            "warmup_done": self._warmup_done,
            "class_count": len(self.class_names),
            "input_size": self.input_size,
            "device": self.device,
            "half_precision": self.half_precision
        }
        
        if hasattr(self.model, 'model'):
            try:
                # 获取模型参数数量
                total_params = sum(p.numel() for p in self.model.model.parameters())
                info["total_parameters"] = total_params
                
                # 获取模型大小（MB）
                param_size = sum(p.numel() * p.element_size() for p in self.model.model.parameters())
                buffer_size = sum(b.numel() * b.element_size() for b in self.model.model.buffers())
                model_size_mb = (param_size + buffer_size) / (1024 * 1024)
                info["model_size_mb"] = model_size_mb
                
            except Exception as e:
                self.logger.warning(f"获取模型详细信息失败: {e}")
        
        return info
    
    def cleanup(self) -> None:
        """清理资源"""
        try:
            # 清理YOLO模型
            if hasattr(self.model, 'cpu'):
                self.model.cpu()
            
            # 清理CUDA缓存
            if self.device == 'cuda':
                try:
                    import torch
                    torch.cuda.empty_cache()
                except ImportError:
                    pass
            
            # 调用父类清理
            super().cleanup()
            
        except Exception as e:
            self.logger.error(f"YOLOv8插件清理失败: {e}")