"""
配置管理模块
负责加载、读取和保存系统配置
"""

import os
import yaml
import threading
from typing import Any, Dict
from utils.exceptions import ConfigException


class ConfigManager:
    """配置管理器 - 负责加载、读取和保存系统配置"""
    
    def __init__(self, config_path: str = "config.yaml"):
        """初始化配置管理器
        
        Args:
            config_path: 配置文件路径，默认为 config.yaml
        """
        self.config_path = config_path
        self.config: Dict = {}
        # 添加线程安全锁
        self._lock = threading.RLock()
        
    def load_config(self) -> dict:
        """加载配置文件
        
        Returns:
            dict: 配置字典
            
        Raises:
            ConfigException: 配置文件格式错误时抛出
        """
        with self._lock:
            if not os.path.exists(self.config_path):
                # 配置文件不存在时创建默认配置
                self.config = self._create_default_config()
                self.save_config()
                return self.config
            
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    self.config = yaml.safe_load(f) or {}
                return self.config
            except yaml.YAMLError as e:
                raise ConfigException(f"配置文件格式错误: {e}")
            except Exception as e:
                raise ConfigException(f"加载配置文件失败: {e}")
    
    def get(self, key_path: str, default=None) -> Any:
        """获取配置项
        
        Args:
            key_path: 配置路径，使用点分隔，如 "detection.confidence_threshold"
            default: 默认值
            
        Returns:
            配置值或默认值
        """
        with self._lock:
            keys = key_path.split('.')
            value = self.config
            
            for key in keys:
                if isinstance(value, dict) and key in value:
                    value = value[key]
                else:
                    return default
            
            return value
    
    def set(self, key_path: str, value: Any) -> None:
        """设置配置项
        
        Args:
            key_path: 配置路径
            value: 配置值
        """
        with self._lock:
            keys = key_path.split('.')
            config = self.config
            
            # 遍历到倒数第二个键，创建嵌套字典
            for key in keys[:-1]:
                if key not in config or not isinstance(config[key], dict):
                    config[key] = {}
                config = config[key]
            
            # 设置最后一个键的值
            config[keys[-1]] = value
    
    def save_config(self) -> None:
        """保存配置到文件
        
        Raises:
            ConfigException: 保存配置文件失败时抛出
        """
        with self._lock:
            try:
                # 确保目录存在
                config_dir = os.path.dirname(self.config_path)
                if config_dir and not os.path.exists(config_dir):
                    os.makedirs(config_dir)
                
                with open(self.config_path, 'w', encoding='utf-8') as f:
                    yaml.safe_dump(self.config, f, allow_unicode=True, default_flow_style=False)
            except Exception as e:
                raise ConfigException(f"保存配置文件失败: {e}")
    
    def _create_default_config(self) -> dict:
        """创建默认配置
        
        Returns:
            dict: 默认配置字典
        """
        return {
            'system': {
                'app_name': '课堂学生行为分析系统',
                'version': '1.0.0',
                'log_level': 'INFO',
                'log_file': 'logs/app.log'
            },
            'video_input': {
                'default_camera_id': 0,
                'supported_formats': ['mp4', 'avi', 'mov', 'mkv'],
                'frame_skip': 0
            },
            'detection': {
                'model_path': 'models/yolov7-tiny-student-behavior.pt',
                'device': 'cuda',
                'confidence_threshold': 0.5,
                'nms_threshold': 0.4,
                'input_size': [640, 640],
                'class_mapping': {
                    '0': 'HAND_UP',
                    '1': 'READING', 
                    '2': 'WRITING',
                    '3': 'USING_DEVICE',
                    '4': 'HEAD_DOWN',
                    '5': 'SLEEPING'
                }
            },
            'tracking': {
                'track_thresh': 0.5,
                'track_buffer': 30,
                'match_thresh': 0.8,
                'min_box_area': 100
            },
            'behavior_states': [
                {
                    'id': 0,
                    'name': '举手',
                    'color': [0, 255, 0],
                    'label': 'HAND_UP'
                },
                {
                    'id': 1,
                    'name': '阅读',
                    'color': [255, 165, 0],
                    'label': 'READING'
                },
                {
                    'id': 2,
                    'name': '写作',
                    'color': [255, 255, 0],
                    'label': 'WRITING'
                },
                {
                    'id': 3,
                    'name': '使用手机',
                    'color': [0, 255, 255],
                    'label': 'USING_DEVICE'
                },
                {
                    'id': 4,
                    'name': '低头',
                    'color': [255, 0, 0],
                    'label': 'HEAD_DOWN'
                },
                {
                    'id': 5,
                    'name': '趴桌',
                    'color': [128, 0, 128],
                    'label': 'SLEEPING'
                }
            ],
            'gui': {
                'window_width': 1280,
                'window_height': 800,
                'video_display_size': [640, 480],
                'update_interval': 33,
                'theme': 'default'
            },
            'database': {
                'type': 'sqlite',
                'path': 'data/classroom_analysis.db'
            },
            'export': {
                'default_format': 'excel',
                'output_directory': 'exports'
            },
            'monitoring': {
                'enable_performance_monitoring': True,
                'monitoring_interval': 1.0,
                'memory_warning_threshold': 1024,
                'fps_warning_threshold': 15.0
            }
        }
