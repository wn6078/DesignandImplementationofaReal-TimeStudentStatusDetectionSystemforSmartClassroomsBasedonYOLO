# -*- coding: utf-8 -*-
"""
模型管理器模块

提供YOLO11模型的加载、预热和推理管理功能。
需求 3.1: 系统应自动开始模型预热过程
需求 3.4: 如果模型已预热，系统应立即开始处理
需求 4.1: 当模型加载失败时，系统应抛出ModelLoadError异常
"""

import os
import threading
import time
import logging
from typing import Optional, List, Dict, Any
import numpy as np

from core.detection_result import DetectionResult
from core.behavior_state import BehaviorState
from utils.exceptions import ModelLoadError, DetectionError
from utils.exception_handler import ExceptionHandler
from utils.log_manager import LogManager
from utils.config_manager import ConfigManager

# Ultralytics YOLO导入
try:
    from ultralytics import YOLO
    ULTRALYTICS_AVAILABLE = True
except ImportError:
    ULTRALYTICS_AVAILABLE = False
    YOLO = None


class ModelManager:
    """模型管理器
    
    管理YOLO11模型的加载、预热和推理。
    实现需求 3.1: 系统应自动开始模型预热过程
    实现需求 3.4: 如果模型已预热，系统应立即开始处理
    实现需求 4.1: 当模型加载失败时，系统应抛出ModelLoadError异常
    """
    
    def __init__(self, model_path: str, exception_handler: Optional[ExceptionHandler] = None):
        """初始化模型管理器
        
        Args:
            model_path: 模型权重文件路径
            exception_handler: 异常处理器实例
        """
        self.model_path = model_path
        self.model: Optional[YOLO] = None
        self.is_warmed_up = False
        self.is_loading = False
        self.is_warming_up = False
        
        # 线程安全锁
        self.warmup_lock = threading.Lock()
        self.model_lock = threading.Lock()
        
        # 异常处理和日志
        self.exception_handler = exception_handler
        self.logger = LogManager.setup_logger('ModelManager', 'logs/detection.log')
        
        # 模型配置
        self.conf_threshold = 0.5
        self.nms_threshold = 0.4
        self.input_size = (640, 640)
        self.device = 'cuda'  # 将在加载时自动检测
        
        # 类别映射
        self.class_mapping: Dict[int, BehaviorState] = {}
        self.num_classes = 6
        
        # 预热状态
        self.warmup_start_time: Optional[float] = None
        self.warmup_duration: Optional[float] = None
        self.warmup_error: Optional[str] = None
        
        # 性能统计
        self.inference_times: List[float] = []
        self.max_inference_samples = 100
        
        # 从配置加载设置
        self._load_configuration()
        
        # 检查依赖
        self._check_dependencies()
    
    def _check_dependencies(self) -> None:
        """检查必要依赖是否已安装
        
        Raises:
            ModelLoadError: 如果依赖不可用
        """
        if not ULTRALYTICS_AVAILABLE:
            error_msg = "Ultralytics库未安装，请运行: pip install ultralytics"
            self.logger.error(error_msg)
            raise ModelLoadError(
                error_msg,
                model_path=self.model_path,
                error_details={'dependency': 'ultralytics', 'available': False}
            )
    
    def _load_configuration(self) -> None:
        """从配置文件加载设置"""
        try:
            config = ConfigManager()
            detection_config = config.get('detection', {})
            
            # 加载阈值设置
            self.conf_threshold = detection_config.get('conf_threshold', 0.5)
            self.nms_threshold = detection_config.get('nms_threshold', 0.4)
            
            # 加载输入尺寸
            input_size = detection_config.get('input_size', [640, 640])
            self.input_size = tuple(input_size)
            
            # 加载设备设置
            self.device = detection_config.get('device', 'cuda')
            
            # 加载类别映射
            self._load_class_mapping(detection_config)
            
            self.logger.info(f"配置加载完成: conf={self.conf_threshold}, nms={self.nms_threshold}, "
                           f"size={self.input_size}, device={self.device}")
            
        except Exception as e:
            self.logger.warning(f"加载配置失败，使用默认设置: {str(e)}")
            self._set_default_class_mapping()
    
    def _load_class_mapping(self, detection_config: Dict[str, Any]) -> None:
        """从配置加载类别映射
        
        Args:
            detection_config: 检测配置字典
        """
        mapping_config = detection_config.get('class_mapping', {})
        
        # 将配置中的字符串映射转换为BehaviorState枚举
        for class_id, state_name in mapping_config.items():
            class_id = int(class_id)
            try:
                behavior_state = BehaviorState[state_name]
                self.class_mapping[class_id] = behavior_state
            except KeyError:
                self.logger.warning(f"未知的行为状态名称: {state_name}，使用默认状态")
                self.class_mapping[class_id] = BehaviorState.HAND_UP
        
        # 如果配置为空，使用默认映射
        if not self.class_mapping:
            self._set_default_class_mapping()
        else:
            self.logger.info(f"从配置加载类别映射: {len(self.class_mapping)}个类别")
    
    def _set_default_class_mapping(self) -> None:
        """设置默认类别映射"""
        self.class_mapping = {
            0: BehaviorState.HAND_UP,
            1: BehaviorState.READING,
            2: BehaviorState.WRITING,
            3: BehaviorState.USING_DEVICE,
            4: BehaviorState.HEAD_DOWN,
            5: BehaviorState.SLEEPING,
        }
        self.logger.info("使用默认类别映射")
    
    def load_model(self) -> bool:
        """加载YOLO11模型
        
        需求 4.1: 当模型加载失败时，系统应抛出ModelLoadError异常
        
        Returns:
            bool: 加载是否成功
            
        Raises:
            ModelLoadError: 模型加载失败
        """
        with self.model_lock:
            if self.is_loading:
                self.logger.warning("模型正在加载中，请等待")
                return False
            
            self.is_loading = True
            
        try:
            # 检查模型文件是否存在
            if not os.path.exists(self.model_path):
                raise ModelLoadError(
                    f"模型文件不存在: {self.model_path}",
                    model_path=self.model_path,
                    error_details={'file_exists': False}
                )
            
            # 检查文件大小
            file_size = os.path.getsize(self.model_path)
            if file_size == 0:
                raise ModelLoadError(
                    f"模型文件为空: {self.model_path}",
                    model_path=self.model_path,
                    error_details={'file_size': file_size}
                )
            
            self.logger.info(f"开始加载模型: {self.model_path} (大小: {file_size / 1024 / 1024:.2f}MB)")
            
            # 使用Ultralytics API加载模型
            self.model = YOLO(self.model_path)
            
            # 自动检测设备
            self.device = self._detect_device()
            
            self.logger.info(f"模型加载成功: {self.model_path}")
            self.logger.info(f"运行设备: {self.device}")
            self.logger.info(f"类别数量: {self.num_classes}")
            
            return True
            
        except ModelLoadError:
            # 重新抛出ModelLoadError
            raise
        except Exception as e:
            # 包装其他异常为ModelLoadError
            error_msg = f"加载模型失败: {str(e)}"
            self.logger.error(error_msg)
            
            model_error = ModelLoadError(
                error_msg,
                model_path=self.model_path,
                error_details={'original_error': str(e), 'error_type': type(e).__name__}
            )
            
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    model_error, "ModelManager.load_model"
                )
            
            raise model_error
        finally:
            self.is_loading = False
    
    def _detect_device(self) -> str:
        """自动检测运行设备
        
        Returns:
            str: 设备名称 ('cuda' 或 'cpu')
        """
        if self.device.lower() == 'cpu':
            self.logger.info("使用CPU设备进行推理")
            return 'cpu'
        
        # 检查CUDA是否可用
        try:
            import torch
            if torch.cuda.is_available():
                self.logger.info("CUDA可用，使用GPU设备进行推理")
                return 'cuda'
            else:
                self.logger.warning("CUDA不可用，自动回退到CPU设备")
                return 'cpu'
        except ImportError:
            self.logger.warning("PyTorch未安装，无法检测CUDA，使用CPU设备")
            return 'cpu'
        except Exception as e:
            self.logger.warning(f"检测CUDA时出错: {str(e)}，自动回退到CPU设备")
            return 'cpu'
    
    def warmup_model(self) -> bool:
        """预热模型
        
        需求 3.1: 系统应自动开始模型预热过程
        
        Returns:
            bool: 预热是否成功
        """
        with self.warmup_lock:
            if self.is_warmed_up:
                self.logger.info("模型已预热完成")
                return True
            
            if self.is_warming_up:
                self.logger.warning("模型正在预热中，请等待")
                return False
            
            self.is_warming_up = True
            self.warmup_error = None
        
        try:
            # 检查模型是否已加载
            if self.model is None:
                if not self.load_model():
                    raise ModelLoadError(
                        "无法加载模型进行预热",
                        model_path=self.model_path,
                        error_details={'context': 'warmup'}
                    )
            
            self.logger.info("开始模型预热...")
            self.warmup_start_time = time.time()
            
            # 创建虚拟输入进行预热
            dummy_input = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
            
            # 执行多次预热推理
            warmup_iterations = 3
            for i in range(warmup_iterations):
                self.logger.info(f"预热迭代 {i + 1}/{warmup_iterations}")
                
                # 执行推理
                results = self.model.predict(
                    dummy_input,
                    conf=self.conf_threshold,
                    iou=self.nms_threshold,
                    imgsz=self.input_size[0],
                    device=self.device,
                    verbose=False
                )
                
                # 短暂等待
                time.sleep(0.1)
            
            # 记录预热完成
            self.warmup_duration = time.time() - self.warmup_start_time
            self.is_warmed_up = True
            
            self.logger.info(f"模型预热完成，耗时: {self.warmup_duration:.2f}秒")
            return True
            
        except Exception as e:
            self.warmup_error = str(e)
            error_msg = f"模型预热失败: {str(e)}"
            self.logger.error(error_msg)
            
            if self.exception_handler:
                self.exception_handler.handle_exception(
                    e, "ModelManager.warmup_model",
                    {'model_path': self.model_path}
                )
            
            return False
        finally:
            self.is_warming_up = False
    
    def predict(self, frame: np.ndarray) -> List[DetectionResult]:
        """执行模型推理
        
        需求 3.4: 如果模型已预热，系统应立即开始处理
        
        Args:
            frame: 输入图像帧 (numpy数组，BGR格式)
            
        Returns:
            List[DetectionResult]: 检测结果列表
            
        Raises:
            DetectionError: 推理过程中发生错误
        """
        # 检查模型是否已加载
        if self.model is None:
            raise DetectionError(
                "模型未加载，无法进行推理",
                frame_info={'shape': frame.shape if frame is not None else None},
                model_info={'loaded': False, 'warmed_up': self.is_warmed_up}
            )
        
        # 检查输入帧是否有效
        if frame is None or frame.size == 0:
            raise DetectionError(
                "输入帧为空或无效",
                frame_info={'frame_is_none': frame is None},
                model_info={'loaded': True, 'warmed_up': self.is_warmed_up}
            )
        
        try:
            inference_start_time = time.time()
            
            # 使用Ultralytics API进行推理
            results = self.model.predict(
                frame,
                conf=self.conf_threshold,
                iou=self.nms_threshold,
                imgsz=self.input_size[0],
                device=self.device,
                verbose=False
            )
            
            # 记录推理时间
            inference_time = time.time() - inference_start_time
            self.inference_times.append(inference_time)
            if len(self.inference_times) > self.max_inference_samples:
                self.inference_times.pop(0)
            
            # 转换结果
            detection_results = self._convert_results(results)
            
            return detection_results
            
        except Exception as e:
            raise DetectionError(
                f"模型推理失败: {str(e)}",
                frame_info={
                    'shape': frame.shape if frame is not None else None,
                    'dtype': str(frame.dtype) if frame is not None else None
                },
                model_info={
                    'loaded': True,
                    'warmed_up': self.is_warmed_up,
                    'device': self.device
                },
                context={'original_error': str(e)}
            )
    
    def _convert_results(self, results) -> List[DetectionResult]:
        """将Ultralytics检测结果转换为DetectionResult列表
        
        Args:
            results: Ultralytics model.predict()返回的结果
            
        Returns:
            List[DetectionResult]: DetectionResult列表
        """
        detection_results = []
        
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
                
            for box in boxes:
                try:
                    # 获取边界框坐标
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    
                    # 获取置信度
                    confidence = float(box.conf[0].item())
                    
                    # 获取类别ID
                    class_id = int(box.cls[0].item())
                    
                    # 映射到BehaviorState
                    behavior_state = self._map_class_to_behavior(class_id)
                    
                    # 创建DetectionResult
                    detection_result = DetectionResult(
                        bbox=[float(x1), float(y1), float(x2), float(y2)],
                        confidence=confidence,
                        behavior_state=behavior_state,
                        class_id=class_id
                    )
                    
                    detection_results.append(detection_result)
                    
                except Exception as e:
                    self.logger.warning(f"转换检测结果时出错: {str(e)}")
                    continue
        
        return detection_results
    
    def _map_class_to_behavior(self, class_id: int) -> BehaviorState:
        """将模型输出的class_id映射到BehaviorState
        
        Args:
            class_id: 模型输出的类别ID
            
        Returns:
            BehaviorState: 对应的BehaviorState枚举值
        """
        if class_id in self.class_mapping:
            return self.class_mapping[class_id]
        else:
            # 处理未知class_id的情况
            self.logger.warning(f"未知类别ID: {class_id}，使用默认状态HAND_UP")
            return BehaviorState.HAND_UP  # 默认状态
    
    def is_model_ready(self) -> bool:
        """检查模型是否准备就绪
        
        需求 3.4: 如果模型已预热，系统应立即开始处理
        
        Returns:
            bool: 模型是否准备就绪（已加载且已预热）
        """
        return self.model is not None and self.is_warmed_up
    
    def is_model_loaded(self) -> bool:
        """检查模型是否已加载
        
        Returns:
            bool: 模型是否已加载
        """
        return self.model is not None
    
    def get_warmup_status(self) -> Dict[str, Any]:
        """获取预热状态信息
        
        Returns:
            Dict[str, Any]: 预热状态信息
        """
        return {
            'is_warmed_up': self.is_warmed_up,
            'is_warming_up': self.is_warming_up,
            'warmup_start_time': self.warmup_start_time,
            'warmup_duration': self.warmup_duration,
            'warmup_error': self.warmup_error
        }
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计信息
        
        Returns:
            Dict[str, Any]: 性能统计数据
        """
        stats = {
            'model_loaded': self.is_model_loaded(),
            'model_ready': self.is_model_ready(),
            'warmup_status': self.get_warmup_status()
        }
        
        # 添加推理时间统计
        if self.inference_times:
            stats['inference'] = {
                'avg_time': sum(self.inference_times) / len(self.inference_times),
                'min_time': min(self.inference_times),
                'max_time': max(self.inference_times),
                'sample_count': len(self.inference_times),
                'latest_time': self.inference_times[-1]
            }
        
        return stats
    
    def set_confidence_threshold(self, threshold: float) -> None:
        """设置置信度阈值
        
        Args:
            threshold: 置信度阈值 (0.0 - 1.0)
        """
        if 0.0 <= threshold <= 1.0:
            self.conf_threshold = threshold
            self.logger.info(f"置信度阈值设置为: {threshold}")
        else:
            self.logger.warning(f"无效的置信度阈值: {threshold}，应在0.0-1.0之间")
    
    def set_nms_threshold(self, threshold: float) -> None:
        """设置NMS阈值
        
        Args:
            threshold: NMS阈值 (0.0 - 1.0)
        """
        if 0.0 <= threshold <= 1.0:
            self.nms_threshold = threshold
            self.logger.info(f"NMS阈值设置为: {threshold}")
        else:
            self.logger.warning(f"无效的NMS阈值: {threshold}，应在0.0-1.0之间")
    
    def set_input_size(self, width: int, height: int) -> None:
        """设置输入图像尺寸
        
        Args:
            width: 宽度（必须是32的倍数）
            height: 高度（必须是32的倍数）
        """
        if width % 32 == 0 and height % 32 == 0:
            self.input_size = (width, height)
            self.logger.info(f"输入尺寸设置为: {width}x{height}")
        else:
            self.logger.warning(f"输入尺寸必须是32的倍数，当前值: {width}x{height}")
    
    def set_class_mapping(self, mapping: Dict[int, BehaviorState]) -> None:
        """设置类别映射
        
        Args:
            mapping: class_id到BehaviorState的映射字典
        """
        self.class_mapping = mapping
        self.logger.info(f"类别映射已更新: {len(mapping)}个类别")
    
    def cleanup(self) -> None:
        """清理资源"""
        try:
            with self.model_lock:
                if self.model is not None:
                    # Ultralytics模型不需要显式清理，设置为None即可
                    self.model = None
                    self.logger.info("模型资源已清理")
            
            # 重置状态
            self.is_warmed_up = False
            self.is_warming_up = False
            self.is_loading = False
            self.warmup_start_time = None
            self.warmup_duration = None
            self.warmup_error = None
            
            # 清理统计数据
            self.inference_times.clear()
            
        except Exception as e:
            self.logger.warning(f"清理模型资源时出错: {str(e)}")