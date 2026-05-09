"""
检测器插件基类

定义检测器插件的标准接口和基础实现。
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import numpy as np
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class DetectionResult:
    """检测结果数据结构"""
    bbox: List[float]  # [x1, y1, x2, y2]
    confidence: float
    class_id: int
    class_name: str
    track_id: Optional[int] = None


class BaseDetectorPlugin(ABC):
    """检测器插件基类
    
    所有检测器插件都应该继承此基类并实现抽象方法。
    """
    
    def __init__(self):
        self._initialized = False
        self._config = {}
        self.logger = logging.getLogger(self.__class__.__name__)
    
    @abstractmethod
    def get_info(self):
        """获取插件信息
        
        Returns:
            PluginInfo: 插件信息对象
        """
        pass
    
    @abstractmethod
    def _load_model(self, model_path: str, **kwargs) -> None:
        """加载模型
        
        Args:
            model_path: 模型文件路径
            **kwargs: 其他参数
        """
        pass
    
    @abstractmethod
    def _detect_single(self, frame: np.ndarray) -> List[DetectionResult]:
        """单帧检测
        
        Args:
            frame: 输入帧
            
        Returns:
            检测结果列表
        """
        pass
    
    def initialize(self, config: Dict[str, Any]) -> None:
        """初始化插件
        
        Args:
            config: 配置参数
        """
        try:
            self._config = config
            
            # 加载模型
            model_path = config.get('model_path')
            if not model_path:
                raise ValueError("缺少模型路径配置")
            
            # 创建一个不包含model_path的kwargs字典
            model_kwargs = {k: v for k, v in config.items() if k != 'model_path'}
            self._load_model(model_path, **model_kwargs)
            
            self._initialized = True
            self.logger.info(f"插件 {self.__class__.__name__} 初始化成功")
            
        except Exception as e:
            self.logger.error(f"插件初始化失败: {e}")
            raise
    
    def detect(self, frame: np.ndarray) -> List[DetectionResult]:
        """执行检测
        
        Args:
            frame: 输入帧
            
        Returns:
            检测结果列表
        """
        if not self._initialized:
            raise RuntimeError("插件未初始化")
        
        try:
            return self._detect_single(frame)
        except Exception as e:
            self.logger.error(f"检测失败: {e}")
            return []
    
    def detect_batch(self, frames: List[np.ndarray]) -> List[List[DetectionResult]]:
        """批量检测
        
        Args:
            frames: 输入帧列表
            
        Returns:
            检测结果列表的列表
        """
        if not self._initialized:
            raise RuntimeError("插件未初始化")
        
        try:
            # 默认实现：逐帧检测
            results = []
            for frame in frames:
                frame_results = self._detect_single(frame)
                results.append(frame_results)
            return results
        except Exception as e:
            self.logger.error(f"批量检测失败: {e}")
            return [[] for _ in frames]
    
    def cleanup(self) -> None:
        """清理资源"""
        try:
            self._initialized = False
            self._config = {}
            self.logger.info(f"插件 {self.__class__.__name__} 清理完成")
        except Exception as e:
            self.logger.error(f"插件清理失败: {e}")
    
    def get_config(self) -> Dict[str, Any]:
        """获取当前配置"""
        return self._config.copy()
    
    def is_initialized(self) -> bool:
        """检查是否已初始化"""
        return self._initialized
    
    def validate_frame(self, frame: np.ndarray) -> bool:
        """验证输入帧格式
        
        Args:
            frame: 输入帧
            
        Returns:
            是否有效
        """
        if not isinstance(frame, np.ndarray):
            return False
        
        if len(frame.shape) != 3:
            return False
        
        if frame.shape[2] != 3:  # RGB/BGR
            return False
        
        return True
    
    def preprocess_frame(self, frame: np.ndarray) -> np.ndarray:
        """预处理帧
        
        Args:
            frame: 原始帧
            
        Returns:
            预处理后的帧
        """
        # 默认不做处理
        return frame
    
    def postprocess_results(self, raw_results: Any) -> List[DetectionResult]:
        """后处理检测结果
        
        Args:
            raw_results: 原始检测结果
            
        Returns:
            标准化的检测结果
        """
        # 子类应该重写此方法
        return []