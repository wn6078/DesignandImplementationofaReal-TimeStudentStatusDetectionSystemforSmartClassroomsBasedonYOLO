"""
UI配置数据模型

定义用户界面配置的数据结构，支持序列化、反序列化和验证。
"""

from dataclasses import dataclass, field, asdict
from typing import Dict, Optional, Any
import yaml
import json
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


@dataclass
class UIConfig:
    """
    UI配置数据类
    
    存储用户界面的所有可配置选项，包括主题、布局、性能和告警设置。
    
    Attributes:
        default_page: 默认启动页面 ("monitor" 或 "dashboard")
        theme: 主题名称 ("dark", "light", "elegant_light", "elegant_dark")
        layout_mode: 布局模式 ("auto", "wide", "standard", "compact")
        animation_enabled: 是否启用动画效果
        glassmorphism_enabled: 是否启用毛玻璃效果
        chart_refresh_interval: 图表刷新频率（秒）
        data_retention_days: 数据保留时长（天）
        alert_thresholds: 告警阈值配置
        font_size_scale: 字体大小缩放比例 (0.8-1.5)
        high_contrast_mode: 是否启用高对比度模式
        keyboard_navigation_enabled: 是否启用键盘导航
        reduce_motion: 是否减少动画（辅助功能）
    """
    
    # 界面设置 (Apple风格)
    default_page: str = "monitor"
    theme: str = "dark"  # Apple风格默认深色主题
    layout_mode: str = "auto"
    animation_enabled: bool = True
    glassmorphism_enabled: bool = True  # 毛玻璃效果
    font_size_scale: float = 1.0
    high_contrast_mode: bool = False
    keyboard_navigation_enabled: bool = True
    reduce_motion: bool = False  # 减少动画（辅助功能）
    
    # 性能设置
    chart_refresh_interval: int = 1  # 秒
    max_fps: int = 60  # Apple标准60fps
    enable_gpu_acceleration: bool = True
    auto_reduce_quality: bool = True  # 性能不足时自动降低质量
    
    # 数据设置
    data_retention_days: int = 7
    auto_export_enabled: bool = False
    export_format: str = "excel"  # "excel", "csv", "json"
    default_export_path: str = "data/export.xlsx"  # 默认导出路径
    
    # 告警设置
    alert_thresholds: Dict[str, float] = field(default_factory=lambda: {
        "attention_rate_low": 0.5,  # 专注率低于50%时告警
        "distraction_rate_high": 0.3,  # 走神率高于30%时告警
        "head_down_rate_high": 0.2,  # 低头率高于20%时告警
    })
    alert_sound_enabled: bool = True
    alert_popup_enabled: bool = True
    
    def validate(self) -> tuple[bool, Optional[str]]:
        """
        验证配置的有效性
        
        Returns:
            (is_valid, error_message): 验证结果和错误消息（如果有）
        """
        # 验证default_page
        if self.default_page not in ["monitor", "dashboard"]:
            return False, f"无效的默认页面: {self.default_page}，必须是 'monitor' 或 'dashboard'"
        
        # 验证theme (支持Apple风格主题)
        valid_themes = ["dark", "light", "elegant_light", "elegant_dark"]
        if self.theme not in valid_themes:
            return False, f"无效的主题: {self.theme}，必须是 {valid_themes} 之一"
        
        # 验证layout_mode
        if self.layout_mode not in ["auto", "wide", "standard", "compact"]:
            return False, f"无效的布局模式: {self.layout_mode}"
        
        # 验证chart_refresh_interval
        if not (1 <= self.chart_refresh_interval <= 10):
            return False, f"图表刷新频率必须在1-10秒之间，当前值: {self.chart_refresh_interval}"
        
        # 验证data_retention_days
        if not (1 <= self.data_retention_days <= 365):
            return False, f"数据保留时长必须在1-365天之间，当前值: {self.data_retention_days}"
        
        # 验证font_size_scale
        if not (0.8 <= self.font_size_scale <= 1.5):
            return False, f"字体缩放比例必须在0.8-1.5之间，当前值: {self.font_size_scale}"
        
        # 验证max_fps
        if not (10 <= self.max_fps <= 60):
            return False, f"最大FPS必须在10-60之间，当前值: {self.max_fps}"
        
        # 验证export_format
        if self.export_format not in ["excel", "csv", "json"]:
            return False, f"无效的导出格式: {self.export_format}"
        
        # 验证alert_thresholds
        for key, value in self.alert_thresholds.items():
            if not (0.0 <= value <= 1.0):
                return False, f"告警阈值 {key} 必须在0.0-1.0之间，当前值: {value}"
        
        return True, None
    
    def to_dict(self) -> Dict[str, Any]:
        """
        将配置转换为字典
        
        Returns:
            配置字典
        """
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'UIConfig':
        """
        从字典创建配置对象
        
        Args:
            data: 配置字典
            
        Returns:
            UIConfig实例
        """
        # 过滤掉不存在的字段
        valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered_data = {k: v for k, v in data.items() if k in valid_fields}
        
        return cls(**filtered_data)
    
    def save_to_yaml(self, file_path: str) -> bool:
        """
        保存配置到YAML文件
        
        Args:
            file_path: 文件路径
            
        Returns:
            是否保存成功
        """
        try:
            # 验证配置
            is_valid, error_msg = self.validate()
            if not is_valid:
                logger.error(f"配置验证失败: {error_msg}")
                return False
            
            # 确保目录存在
            Path(file_path).parent.mkdir(parents=True, exist_ok=True)
            
            # 保存到文件
            with open(file_path, 'w', encoding='utf-8') as f:
                yaml.dump(self.to_dict(), f, allow_unicode=True, default_flow_style=False)
            
            logger.info(f"配置已保存到: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"保存配置失败: {e}", exc_info=True)
            return False
    
    @classmethod
    def load_from_yaml(cls, file_path: str) -> Optional['UIConfig']:
        """
        从YAML文件加载配置
        
        Args:
            file_path: 文件路径
            
        Returns:
            UIConfig实例，如果加载失败则返回None
        """
        try:
            if not Path(file_path).exists():
                logger.warning(f"配置文件不存在: {file_path}，使用默认配置")
                return cls()
            
            with open(file_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            
            if not data:
                logger.warning(f"配置文件为空: {file_path}，使用默认配置")
                return cls()
            
            config = cls.from_dict(data)
            
            # 验证配置
            is_valid, error_msg = config.validate()
            if not is_valid:
                logger.error(f"配置验证失败: {error_msg}，使用默认配置")
                return cls()
            
            logger.info(f"配置已从 {file_path} 加载")
            return config
            
        except yaml.YAMLError as e:
            logger.error(f"YAML解析错误: {e}，使用默认配置")
            return cls()
        except Exception as e:
            logger.error(f"加载配置失败: {e}，使用默认配置", exc_info=True)
            return cls()
    
    def save_to_json(self, file_path: str) -> bool:
        """
        保存配置到JSON文件
        
        Args:
            file_path: 文件路径
            
        Returns:
            是否保存成功
        """
        try:
            # 验证配置
            is_valid, error_msg = self.validate()
            if not is_valid:
                logger.error(f"配置验证失败: {error_msg}")
                return False
            
            # 确保目录存在
            Path(file_path).parent.mkdir(parents=True, exist_ok=True)
            
            # 保存到文件
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
            
            logger.info(f"配置已保存到: {file_path}")
            return True
            
        except Exception as e:
            logger.error(f"保存配置失败: {e}", exc_info=True)
            return False
    
    @classmethod
    def load_from_json(cls, file_path: str) -> Optional['UIConfig']:
        """
        从JSON文件加载配置
        
        Args:
            file_path: 文件路径
            
        Returns:
            UIConfig实例，如果加载失败则返回None
        """
        try:
            if not Path(file_path).exists():
                logger.warning(f"配置文件不存在: {file_path}，使用默认配置")
                return cls()
            
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if not data:
                logger.warning(f"配置文件为空: {file_path}，使用默认配置")
                return cls()
            
            config = cls.from_dict(data)
            
            # 验证配置
            is_valid, error_msg = config.validate()
            if not is_valid:
                logger.error(f"配置验证失败: {error_msg}，使用默认配置")
                return cls()
            
            logger.info(f"配置已从 {file_path} 加载")
            return config
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析错误: {e}，使用默认配置")
            return cls()
        except Exception as e:
            logger.error(f"加载配置失败: {e}，使用默认配置", exc_info=True)
            return cls()
    
    def merge_with_defaults(self, defaults: 'UIConfig') -> 'UIConfig':
        """
        将当前配置与默认配置合并，缺失的字段使用默认值
        
        Args:
            defaults: 默认配置
            
        Returns:
            合并后的配置
        """
        merged_dict = defaults.to_dict()
        merged_dict.update(self.to_dict())
        return UIConfig.from_dict(merged_dict)
    
    def __str__(self) -> str:
        """字符串表示"""
        return f"UIConfig(page={self.default_page}, theme={self.theme}, layout={self.layout_mode})"
    
    def __repr__(self) -> str:
        """详细字符串表示"""
        return (f"UIConfig(default_page='{self.default_page}', theme='{self.theme}', "
                f"layout_mode='{self.layout_mode}', animation_enabled={self.animation_enabled}, "
                f"chart_refresh_interval={self.chart_refresh_interval}s, "
                f"data_retention_days={self.data_retention_days})")
