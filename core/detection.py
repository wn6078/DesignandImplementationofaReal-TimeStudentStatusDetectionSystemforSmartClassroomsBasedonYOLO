# -*- coding: utf-8 -*-
"""
检测模块 - YOLO11 (Ultralytics) 实现

集成YOLO11模型进行学生目标检测和行为状态识别。
使用Ultralytics官方API，简化代码结构，支持6个行为类别检测。
"""

import os
from typing import List, Optional, Dict, Callable, Tuple, Any
import numpy as np

from core.detection_result import DetectionResult
from core.behavior_state import BehaviorState
from core.cache_manager import CacheManager
from core.cpu_optimizer import CPUOptimizer, CPUOptimizationConfig
from utils.log_manager import LogManager
from utils.config_manager import ConfigManager

# Ultralytics YOLO导入
try:
    from ultralytics import YOLO
    ULTRALYTICS_AVAILABLE = True
except ImportError:
    ULTRALYTICS_AVAILABLE = False
    YOLO = None


class DetectionModule:
    """
    检测模块 - 集成YOLO11 (Ultralytics)
    
    负责加载YOLO11模型并对输入帧进行学生目标检测和行为状态识别。
    使用Ultralytics官方API进行模型加载和推理。
    """
    
    def __init__(self, model_path: Optional[str] = None, device: str = 'cuda', enable_cache: bool = True, enable_cpu_optimization: bool = True):
        """
        初始化检测模块
        
        Args:
            model_path: 模型权重文件路径，如果为None则不立即加载
            device: 运行设备 ('cuda' 或 'cpu')，如果CUDA不可用会自动回退到CPU
            enable_cache: 是否启用缓存功能
            enable_cpu_optimization: 是否启用CPU优化
        """
        self.model = None
        self.conf_threshold = 0.5
        self.nms_threshold = 0.4
        self.input_size = (640, 640)
        self.num_classes = 6
        self.class_mapping: Dict[int, BehaviorState] = {}
        
        # 缓存相关
        self.enable_cache = enable_cache
        self.cache_manager: Optional[CacheManager] = None
        if enable_cache:
            self.cache_manager = CacheManager(
                memory_cache_size=100,
                disk_cache_dir="cache/detection",
                disk_cache_size_mb=200,
                enable_prewarming=True
            )
        
        # CPU优化相关
        self.enable_cpu_optimization = enable_cpu_optimization
        self.cpu_optimizer: Optional[CPUOptimizer] = None
        if enable_cpu_optimization:
            cpu_config = CPUOptimizationConfig(
                enable_openmp=True,
                enable_multicore_inference=True,
                enable_memory_optimization=True,
                memory_pool_size_mb=256,
                batch_size_per_core=2
            )
            self.cpu_optimizer = CPUOptimizer(config=cpu_config)
        
        # 新增：可用性状态和错误信息属性
        self._is_available = False
        self._error_message: Optional[str] = None
        
        self.logger = LogManager.setup_logger('DetectionModule', 'logs/detection.log')
        
        # 设备自动回退：检测CUDA是否可用
        self.device = self._select_device(device)
        
        # 检查依赖是否可用
        self._check_dependencies()
        
        # 从配置加载类别映射
        self._load_class_mapping()
        
        # 如果提供了模型路径，立即加载
        if model_path:
            self.load_model(model_path)
    
    def _select_device(self, requested_device: str) -> str:
        """
        选择运行设备，如果CUDA不可用则自动回退到CPU
        
        Args:
            requested_device: 请求的设备 ('cuda' 或 'cpu')
            
        Returns:
            实际使用的设备字符串
        """
        if requested_device.lower() == 'cpu':
            self.logger.info("使用CPU设备进行推理")
            return 'cpu'
        
        # 检查CUDA是否可用
        try:
            import torch
            if torch.cuda.is_available():
                self.logger.info(f"CUDA可用，使用GPU设备进行推理")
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
    
    def _check_dependencies(self) -> bool:
        """
        检查必要依赖是否已安装
        
        Returns:
            True如果依赖可用，False如果缺少依赖
        """
        if not ULTRALYTICS_AVAILABLE:
            self._error_message = "Ultralytics库未安装，请运行: pip install ultralytics"
            self.logger.error(self._error_message)
            return False
        return True
    
    @property
    def is_available(self) -> bool:
        """
        检测模块是否可用
        
        Returns:
            True如果模块可用（依赖已安装且模型已加载），否则False
        """
        return self._is_available
    
    @property
    def error_message(self) -> Optional[str]:
        """
        获取错误信息
        
        Returns:
            错误信息字符串，如果没有错误则返回None
        """
        return self._error_message
    
    def _load_class_mapping(self):
        """从配置文件加载类别映射"""
        try:
            config = ConfigManager()
            detection_config = config.get('detection', {})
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
                self.class_mapping = {
                    0: BehaviorState.HAND_UP,
                    1: BehaviorState.READING,
                    2: BehaviorState.WRITING,
                    3: BehaviorState.USING_DEVICE,
                    4: BehaviorState.HEAD_DOWN,
                    5: BehaviorState.SLEEPING,
                }
                self.logger.info("使用默认类别映射")
            else:
                self.logger.info(f"从配置加载类别映射: {len(self.class_mapping)}个类别")
                
        except Exception as e:
            self.logger.warning(f"加载类别映射配置失败: {str(e)}，使用默认映射")
            self.class_mapping = {
                0: BehaviorState.HAND_UP,
                1: BehaviorState.READING,
                2: BehaviorState.WRITING,
                3: BehaviorState.USING_DEVICE,
                4: BehaviorState.HEAD_DOWN,
                5: BehaviorState.SLEEPING,
            }

    
    def load_model(self, model_path: str) -> bool:
        """
        使用Ultralytics API加载YOLO11模型
        
        Args:
            model_path: 模型权重文件路径
            
        Returns:
            True如果加载成功，False如果失败
        """
        try:
            # 检查Ultralytics是否可用
            if not ULTRALYTICS_AVAILABLE:
                self._error_message = "Ultralytics库未安装，请运行: pip install ultralytics"
                self.logger.error(self._error_message)
                self._is_available = False
                return False
            
            # 检查模型文件是否存在
            if not os.path.exists(model_path):
                self._error_message = f"模型文件不存在: {model_path}"
                self.logger.error(self._error_message)
                self._is_available = False
                return False
            
            # 使用Ultralytics API加载模型
            self.model = YOLO(model_path)
            
            # 获取模型类别信息
            if hasattr(self.model, 'names'):
                model_classes = self.model.names
                self.logger.info(f"成功加载模型，检测到 {len(model_classes)} 个类别分类。")
            
            # 设置设备
            # Ultralytics会自动处理设备选择，但我们可以在predict时指定
            self.logger.info(f"成功加载YOLO11模型: {model_path}")
            self.logger.info(f"运行设备: {self.device}")
            self.logger.info(f"类别数量: {self.num_classes}")
            self.logger.warning(f"当前类别映射: {self.class_mapping}")
            
            # 标记为可用
            self._is_available = True
            self._error_message = None
            
            return True
            
        except Exception as e:
            self._error_message = f"加载模型失败: {str(e)}"
            self.logger.error(self._error_message)
            self.model = None
            self._is_available = False
            return False
    
    def detect(self, frame: np.ndarray) -> List[DetectionResult]:
        """
        对单帧进行检测（支持缓存）
        
        Args:
            frame: 输入图像帧 (numpy数组，BGR格式)
            
        Returns:
            检测结果列表，如果检测失败或无检测结果则返回空列表
        """
        # 检查模块是否可用
        if not self._is_available:
            self.logger.warning("检测模块不可用，无法进行检测")
            return []
        
        # 检查模型是否已加载
        if self.model is None:
            self.logger.warning("模型未加载，无法进行检测")
            return []
        
        # 检查输入帧是否有效
        if frame is None or frame.size == 0:
            self.logger.warning("输入帧为空或无效")
            return []
        
        # 尝试从缓存获取结果
        if self.enable_cache and self.cache_manager:
            cached_result = self.cache_manager.get_frame_detection_cache(frame)
            if cached_result is not None:
                self.logger.warning(f"⚠️ 使用了缓存的检测结果，跳过实际检测！缓存结果数量: {len(cached_result)}")
                return cached_result
        
        try:
            # 使用Ultralytics API进行推理
            results = self.model.predict(
                frame,
                conf=self.conf_threshold,
                iou=self.nms_threshold,
                imgsz=self.input_size[0],
                device=self.device,
                verbose=False
            )
            # 转换结果
            detection_results = self._convert_results(results)
            
            # 缓存结果
            if self.enable_cache and self.cache_manager:
                self.cache_manager.put_frame_detection_cache(frame, detection_results)
                self.logger.debug("检测结果已缓存")
            
            return detection_results
            
        except Exception as e:
            # 增强的异常处理：记录详细错误并继续运行
            self.logger.error(f"检测过程出错: {str(e)}")
            # 不设置_is_available为False，允许后续帧继续尝试检测
            # 返回空列表而不是抛出异常，确保系统稳定运行
            return []
    
    def detect_batch(self, frames: List[np.ndarray]) -> List[List[DetectionResult]]:
        """
        对多帧进行批量检测（支持缓存和CPU优化）
        
        Args:
            frames: 输入图像帧列表 (numpy数组列表，BGR格式)
            
        Returns:
            检测结果列表的列表，每个子列表对应一帧的检测结果
        """
        # 检查模块是否可用
        if not self._is_available:
            self.logger.warning("检测模块不可用，无法进行批量检测")
            return [[] for _ in frames]
        
        # 检查模型是否已加载
        if self.model is None:
            self.logger.warning("模型未加载，无法进行批量检测")
            return [[] for _ in frames]
        
        # 检查输入帧是否有效
        if not frames or len(frames) == 0:
            self.logger.warning("输入帧列表为空")
            return []
        
        # 如果启用CPU优化且使用CPU设备，使用优化的批量推理
        if (self.enable_cpu_optimization and 
            self.cpu_optimizer and 
            self.device == 'cpu'):
            
            return self._optimized_batch_detect(frames)
        else:
            return self._standard_batch_detect(frames)
    
    def _optimized_batch_detect(self, frames: List[np.ndarray]) -> List[List[DetectionResult]]:
        """
        使用CPU优化的批量检测
        
        Args:
            frames: 输入图像帧列表
            
        Returns:
            检测结果列表的列表
        """
        try:
            # 使用CPU优化器进行批量推理
            results = self.cpu_optimizer.optimize_inference_batch(
                inference_func=self._single_frame_inference,
                batch_data=frames,
                use_cache=self.enable_cache
            )
            
            return results
            
        except Exception as e:
            self.logger.error(f"CPU优化批量检测失败: {str(e)}")
            # 回退到标准批量检测
            return self._standard_batch_detect(frames)
    
    def _standard_batch_detect(self, frames: List[np.ndarray]) -> List[List[DetectionResult]]:
        """
        标准批量检测（原有实现）
        
        Args:
            frames: 输入图像帧列表
            
        Returns:
            检测结果列表的列表
        """
        batch_results = []
        frames_to_process = []
        frame_indices = []
        
        # 检查缓存并分离需要处理的帧
        for i, frame in enumerate(frames):
            if frame is None or frame.size == 0:
                batch_results.append([])
                continue
            
            # 尝试从缓存获取结果
            cached_result = None
            if self.enable_cache and self.cache_manager:
                cached_result = self.cache_manager.get_frame_detection_cache(frame)
            
            if cached_result is not None:
                batch_results.append(cached_result)
                self.logger.debug(f"帧 {i} 使用缓存结果")
            else:
                # 需要处理的帧
                frames_to_process.append(frame)
                frame_indices.append(i)
                batch_results.append([])  # 占位符
        
        # 批量处理未缓存的帧
        if frames_to_process:
            try:
                # 使用Ultralytics API进行批量推理
                results = self.model.predict(
                    frames_to_process,
                    conf=self.conf_threshold,
                    iou=self.nms_threshold,
                    imgsz=self.input_size[0],
                    device=self.device,
                    verbose=False
                )
                
                # 转换结果并更新缓存
                for j, result in enumerate(results):
                    frame_idx = frame_indices[j]
                    frame = frames_to_process[j]
                    
                    # 转换单帧结果
                    frame_results = self._convert_results([result])
                    batch_results[frame_idx] = frame_results
                    
                    # 缓存结果
                    if self.enable_cache and self.cache_manager:
                        self.cache_manager.put_frame_detection_cache(frame, frame_results)
                        self.logger.debug(f"帧 {frame_idx} 检测结果已缓存")
                
            except Exception as e:
                # 增强的异常处理：记录详细错误并继续运行
                self.logger.error(f"批量检测过程出错: {str(e)}")
                # 为未处理的帧返回空结果
                for frame_idx in frame_indices:
                    batch_results[frame_idx] = []
        
        return batch_results
    
    def _single_frame_inference(self, frame: np.ndarray, use_cache: bool = True) -> List[DetectionResult]:
        """
        单帧推理（用于CPU优化器）
        
        Args:
            frame: 输入图像帧
            use_cache: 是否使用缓存
            
        Returns:
            检测结果列表
        """
        # 检查输入帧是否有效
        if frame is None or frame.size == 0:
            return []
        
        # 尝试从缓存获取结果
        if use_cache and self.enable_cache and self.cache_manager:
            cached_result = self.cache_manager.get_frame_detection_cache(frame)
            if cached_result is not None:
                return cached_result
        
        try:
            # 使用Ultralytics API进行推理
            results = self.model.predict(
                frame,
                conf=self.conf_threshold,
                iou=self.nms_threshold,
                imgsz=self.input_size[0],
                device=self.device,
                verbose=False
            )
            
            # 转换结果
            detection_results = self._convert_results(results)
            
            # 缓存结果
            if use_cache and self.enable_cache and self.cache_manager:
                self.cache_manager.put_frame_detection_cache(frame, detection_results)
            
            return detection_results
            
        except Exception as e:
            self.logger.error(f"单帧推理出错: {str(e)}")
            return []
    
    def _convert_results(self, results) -> List[DetectionResult]:
        """
        将Ultralytics检测结果转换为DetectionResult列表
        
        Args:
            results: Ultralytics model.predict()返回的结果
            
        Returns:
            DetectionResult列表
        """
        detection_results = []
        class_id_counts = {}  # 统计每个类别ID的数量
        
        # 初始化帧计数器
        if not hasattr(self, '_frame_count'):
            self._frame_count = 0
        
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
                    
                    # 统计类别ID
                    class_id_counts[class_id] = class_id_counts.get(class_id, 0) + 1
                    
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
        
        # 输出类别ID统计（每10帧输出一次，避免日志过多）
        if class_id_counts:
            self._frame_count += 1
            if self._frame_count % 10 == 0:
                # 获取模型原始类别名称
                model_class_names = {}
                if hasattr(self.model, 'names'):
                    for cid in class_id_counts.keys():
                        model_class_names[cid] = self.model.names.get(cid, f'class_{cid}')
                
                # 获取映射后的行为状态名称
                state_names = {cid: self.class_mapping[cid].name for cid in class_id_counts.keys() if cid in self.class_mapping}
                
                self.logger.warning(f"[帧 {self._frame_count}] 检测到的类别分布: {class_id_counts}")
                self.logger.warning(f"  模型原始类别: {model_class_names}")
                self.logger.warning(f"  映射后行为状态: {state_names}")
        
        return detection_results
    
    def _map_class_to_behavior(self, class_id: int) -> BehaviorState:
        """
        将模型输出的class_id映射到BehaviorState
        
        Args:
            class_id: 模型输出的类别ID
            
        Returns:
            对应的BehaviorState枚举值，未知ID返回FOCUSED作为默认值
        """
        if class_id in self.class_mapping:
            return self.class_mapping[class_id]
        else:
            # 处理未知class_id的情况
            self.logger.warning(f"未知类别ID: {class_id}，使用默认状态HAND_UP")
            return BehaviorState.HAND_UP  # 默认状态
    
    def validate_class_mapping(self) -> bool:
        """
        验证类别映射配置是否完整
        
        Returns:
            True如果映射完整（包含0-5所有类别），否则False
        """
        expected_classes = set(range(self.num_classes))
        actual_classes = set(self.class_mapping.keys())
        
        if expected_classes == actual_classes:
            self.logger.info("类别映射验证通过：所有类别已配置")
            return True
        
        missing = expected_classes - actual_classes
        extra = actual_classes - expected_classes
        
        if missing:
            self.logger.warning(f"类别映射缺少以下类别ID: {missing}")
        if extra:
            self.logger.warning(f"类别映射包含额外的类别ID: {extra}")
        
        return False

    
    def set_confidence_threshold(self, threshold: float):
        """
        设置置信度阈值
        
        Args:
            threshold: 置信度阈值 (0.0 - 1.0)
        """
        if 0.0 <= threshold <= 1.0:
            self.conf_threshold = threshold
            self.logger.info(f"置信度阈值设置为: {threshold}")
        else:
            self.logger.warning(f"无效的置信度阈值: {threshold}，应在0.0-1.0之间")
    
    def set_nms_threshold(self, threshold: float):
        """
        设置NMS阈值
        
        Args:
            threshold: NMS阈值 (0.0 - 1.0)
        """
        if 0.0 <= threshold <= 1.0:
            self.nms_threshold = threshold
            self.logger.info(f"NMS阈值设置为: {threshold}")
        else:
            self.logger.warning(f"无效的NMS阈值: {threshold}，应在0.0-1.0之间")
    
    def set_input_size(self, width: int, height: int):
        """
        设置输入图像尺寸
        
        Args:
            width: 宽度（必须是32的倍数）
            height: 高度（必须是32的倍数）
        """
        if width % 32 == 0 and height % 32 == 0:
            self.input_size = (width, height)
            self.logger.info(f"输入尺寸设置为: {width}x{height}")
        else:
            self.logger.warning(f"输入尺寸必须是32的倍数，当前值: {width}x{height}")
    
    def set_class_mapping(self, mapping: Dict[int, BehaviorState]):
        """
        设置类别映射
        
        Args:
            mapping: class_id到BehaviorState的映射字典
        """
        self.class_mapping = mapping
        self.logger.info(f"类别映射已更新: {len(mapping)}个类别")
    
    def get_model(self):
        """
        获取内部模型实例（用于测试验证）
        
        Returns:
            YOLO模型实例或None
        """
        return self.model
    
    def is_model_loaded(self) -> bool:
        """
        检查模型是否已加载
        
        Returns:
            True如果模型已加载，否则False
        """
        return self.model is not None
    
    def get_cache_stats(self) -> Optional[Dict]:
        """
        获取缓存统计信息
        
        Returns:
            缓存统计信息字典，如果缓存未启用返回None
        """
        if self.enable_cache and self.cache_manager:
            stats = self.cache_manager.get_cache_stats()
            return {
                'memory_hits': stats.memory_hits,
                'disk_hits': stats.disk_hits,
                'misses': stats.misses,
                'evictions': stats.evictions,
                'total_requests': stats.total_requests,
                'hit_rate': stats.hit_rate,
                'memory_cache_size': stats.memory_cache_size,
                'disk_cache_size_mb': stats.disk_cache_size_mb
            }
        return None
    
    def clear_cache(self) -> bool:
        """
        清空检测缓存
        
        Returns:
            True如果成功清空，False如果缓存未启用
        """
        if self.enable_cache and self.cache_manager:
            self.cache_manager.clear_cache()
            self.logger.info("检测缓存已清空")
            return True
        return False
    
    def get_cache_optimization_suggestions(self) -> List[str]:
        """
        获取缓存优化建议
        
        Returns:
            优化建议列表，如果缓存未启用返回空列表
        """
        if self.enable_cache and self.cache_manager:
            return self.cache_manager.get_optimization_suggestions()
        return []
    
    def get_cpu_optimization_stats(self) -> Optional[Dict[str, Any]]:
        """
        获取CPU优化统计信息
        
        Returns:
            CPU优化统计信息，如果CPU优化未启用返回None
        """
        if self.enable_cpu_optimization and self.cpu_optimizer:
            return self.cpu_optimizer.get_optimization_stats()
        return None
    
    def optimize_cpu_usage(self) -> Optional[Dict[str, Any]]:
        """
        优化CPU使用
        
        Returns:
            优化结果信息，如果CPU优化未启用返回None
        """
        if self.enable_cpu_optimization and self.cpu_optimizer:
            return self.cpu_optimizer.optimize_cpu_usage()
        return None
    
    def enable_cache_prewarming(self, data_provider: Callable[[], List[Tuple[str, Any]]]) -> bool:
        """
        启用缓存预热
        
        Args:
            data_provider: 数据提供函数
            
        Returns:
            True如果成功启用，False如果缓存未启用
        """
        if self.enable_cache and self.cache_manager:
            self.cache_manager.register_prewarming_callback(data_provider)
            self.logger.info("缓存预热已启用")
            return True
        return False
    
    def invalidate_cache(self, pattern: Optional[str] = None) -> int:
        """
        使缓存失效
        
        Args:
            pattern: 键模式，如果为None则清空所有缓存
            
        Returns:
            失效的缓存项数量，如果缓存未启用返回0
        """
        if self.enable_cache and self.cache_manager:
            count = self.cache_manager.invalidate_cache(pattern)
            self.logger.info(f"使 {count} 个缓存项失效")
            return count
        return 0
    
    def shutdown(self) -> None:
        """
        关闭检测模块，清理资源
        """
        if self.enable_cache and self.cache_manager:
            self.cache_manager.shutdown()
            self.logger.info("缓存管理器已关闭")
        
        if self.enable_cpu_optimization and self.cpu_optimizer:
            self.cpu_optimizer.shutdown()
            self.logger.info("CPU优化器已关闭")
        
        self.model = None
        self._is_available = False
        self.logger.info("检测模块已关闭")
