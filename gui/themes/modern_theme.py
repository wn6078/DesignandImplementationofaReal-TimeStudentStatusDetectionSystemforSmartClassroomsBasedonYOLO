"""
ModernTheme - 现代化主题管理类

负责加载和管理主题配置，提供统一的视觉参数访问接口。
支持深色/浅色主题切换，并应用主题到整个应用。
"""

import os
import logging
from typing import Dict, List, Optional, Any
import yaml
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QPalette, QColor
from functools import lru_cache
import time

# 配置日志
logger = logging.getLogger(__name__)


class ModernTheme:
    """现代化主题配置类
    
    从YAML文件加载主题配置，提供统一的视觉参数访问接口。
    支持深色/浅色主题切换。
    """
    
    def __init__(self, config_path: str = "config/theme_config.yaml"):
        """初始化主题配置
        
        Args:
            config_path: 配置文件路径，默认为 config/theme_config.yaml
        """
        logger.info(f"初始化ModernTheme，配置文件路径: {config_path}")
        self._config_path = config_path
        self._config: Dict[str, Any] = {}
        self._current_theme = "dark"  # 默认深色主题
        
        # 配置缓存
        self._cache: Dict[str, Any] = {}
        self._cache_enabled = True
        
        # 加载配置文件
        start_time = time.time()
        success = self._load_config(config_path)
        load_time = (time.time() - start_time) * 1000  # 转换为毫秒
        
        if not success:
            logger.warning("配置文件加载失败，使用默认配置")
        else:
            logger.info(f"ModernTheme初始化完成，配置加载时间: {load_time:.2f}ms")
    
    def _load_config(self, path: str) -> bool:
        """加载YAML配置文件
        
        Args:
            path: 配置文件路径
            
        Returns:
            bool: 加载是否成功
        """
        logger.debug(f"开始加载配置文件: {path}")
        
        try:
            # 检查文件是否存在
            if not os.path.exists(path):
                logger.warning(f"配置文件未找到: {path}，使用默认配置")
                self._config = self._get_default_config()
                return False
            
            # 读取并解析YAML文件
            logger.debug(f"读取配置文件: {path}")
            with open(path, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f)
            
            # 验证配置结构
            if not isinstance(self._config, dict):
                logger.error(f"配置文件格式错误: 根节点必须是字典类型")
                self._config = self._get_default_config()
                return False
            
            logger.info(f"成功加载主题配置: {path}")
            logger.debug(f"配置包含的主要键: {list(self._config.keys())}")
            return True
            
        except yaml.YAMLError as e:
            logger.error(f"配置文件解析错误: {e}，使用默认配置")
            self._config = self._get_default_config()
            return False
            
        except IOError as e:
            logger.error(f"读取配置文件失败: {e}，使用默认配置")
            self._config = self._get_default_config()
            return False
            
        except Exception as e:
            logger.error(f"加载配置文件时发生未知错误: {e}，使用默认配置")
            self._config = self._get_default_config()
            return False
    
    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置
        
        当配置文件缺失或解析失败时使用。
        
        Returns:
            Dict: 默认配置字典
        """
        logger.debug("使用默认配置")
        return {
            "colors": {
                "dark": {
                    "background": "#1d1d1f",
                    "card_bg": "#2d2d2f",
                    "card_bg_hover": "#3d3d3f",
                    "text_primary": "#f5f5f7",
                    "text_secondary": "#a1a1a6",
                    "accent": "#0071e3",
                    "success": "#30d158",
                    "warning": "#ff9f0a",
                    "error": "#ff3b30"
                },
                "light": {
                    "background": "#ffffff",
                    "card_bg": "#f5f5f7",
                    "card_bg_hover": "#e8e8ed",
                    "text_primary": "#1d1d1f",
                    "text_secondary": "#6e6e73",
                    "accent": "#0071e3",
                    "success": "#30d158",
                    "warning": "#ff9f0a",
                    "error": "#ff3b30"
                }
            },
            "gradients": {
                "purple": ["#6366f1", "#8b5cf6"],
                "green": ["#10b981", "#34d399"],
                "orange": ["#f59e0b", "#fbbf24"],
                "blue": ["#3b82f6", "#60a5fa"]
            },
            "spacing": {
                "xs": 8,
                "sm": 16,
                "md": 24,
                "lg": 32,
                "xl": 48
            },
            "radius": {
                "sm": 8,
                "md": 12,
                "lg": 16,
                "xl": 24
            },
            "shadow": {
                "light": {
                    "offset_x": 0,
                    "offset_y": 2,
                    "blur_radius": 8,
                    "color": "rgba(0, 0, 0, 0.1)"
                },
                "medium": {
                    "offset_x": 0,
                    "offset_y": 4,
                    "blur_radius": 16,
                    "color": "rgba(0, 0, 0, 0.2)"
                }
            },
            "animation": {
                "duration": {
                    "fast": 150,
                    "normal": 300,
                    "slow": 500
                },
                "easing": "OutCubic",
                "hover_scale": 1.02,
                "click_scale": 0.95
            },
            "typography": {
                "font_size": {
                    "hero": 48,
                    "h1": 32,
                    "h2": 24,
                    "h3": 20,
                    "body": 16,
                    "caption": 12
                },
                "font_weight": {
                    "regular": 400,
                    "medium": 500,
                    "semibold": 600,
                    "bold": 700
                }
            }
        }
    
    def get_color(self, color_name: str) -> str:
        """获取颜色值
        
        Args:
            color_name: 颜色名称（如 "background", "accent", "text_primary"）
            
        Returns:
            str: 十六进制颜色值（如 "#1d1d1f"）
        """
        # 检查缓存
        cache_key = f"color_{self._current_theme}_{color_name}"
        if self._cache_enabled and cache_key in self._cache:
            return self._cache[cache_key]
        
        logger.debug(f"获取颜色: {color_name} (主题: {self._current_theme})")
        
        try:
            colors = self._config.get("colors", {})
            theme_colors = colors.get(self._current_theme, {})
            color = theme_colors.get(color_name)
            
            if color is None:
                logger.warning(f"颜色 '{color_name}' 在主题 '{self._current_theme}' 中未找到，使用默认值 #000000")
                color = "#000000"  # 默认黑色
            
            # 缓存结果
            if self._cache_enabled:
                self._cache[cache_key] = color
            
            logger.debug(f"颜色 '{color_name}' = {color}")
            return color
            
        except Exception as e:
            logger.error(f"获取颜色 '{color_name}' 时发生错误: {e}，使用默认值")
            return "#000000"
    
    def get_gradient(self, gradient_name: str) -> List[str]:
        """获取渐变颜色列表
        
        Args:
            gradient_name: 渐变名称（如 "purple", "green", "orange"）
            
        Returns:
            List[str]: 颜色列表（如 ["#6366f1", "#8b5cf6"]）
        """
        logger.debug(f"获取渐变: {gradient_name}")
        
        try:
            gradients = self._config.get("gradients", {})
            gradient = gradients.get(gradient_name)
            
            if gradient is None:
                logger.warning(f"渐变 '{gradient_name}' 未找到，使用默认紫色渐变")
                return ["#6366f1", "#8b5cf6"]  # 默认紫色渐变
            
            # 支持两种格式：简单列表或带colors键的字典
            if isinstance(gradient, dict):
                colors = gradient.get("colors", ["#6366f1", "#8b5cf6"])
                logger.debug(f"渐变 '{gradient_name}' = {colors}")
                return colors
            elif isinstance(gradient, list):
                logger.debug(f"渐变 '{gradient_name}' = {gradient}")
                return gradient
            else:
                logger.warning(f"渐变 '{gradient_name}' 格式不正确，使用默认紫色渐变")
                return ["#6366f1", "#8b5cf6"]
            
        except Exception as e:
            logger.error(f"获取渐变 '{gradient_name}' 时发生错误: {e}，使用默认值")
            return ["#6366f1", "#8b5cf6"]
    
    def get_gradient_direction(self, gradient_name: str) -> str:
        """获取渐变方向
        
        Args:
            gradient_name: 渐变名称（如 "purple", "green", "orange"）
            
        Returns:
            str: 渐变方向（"horizontal", "vertical", "diagonal"）
        """
        logger.debug(f"获取渐变方向: {gradient_name}")
        
        try:
            gradients = self._config.get("gradients", {})
            gradient = gradients.get(gradient_name)
            
            if gradient is None or not isinstance(gradient, dict):
                logger.debug(f"渐变 '{gradient_name}' 未定义方向，使用默认垂直方向")
                return "vertical"  # 默认垂直方向
            
            direction = gradient.get("direction", "vertical")
            logger.debug(f"渐变 '{gradient_name}' 方向 = {direction}")
            return direction
            
        except Exception as e:
            logger.error(f"获取渐变方向 '{gradient_name}' 时发生错误: {e}，使用默认值")
            return "vertical"
    
    def get_spacing(self, size: str) -> int:
        """获取间距值
        
        Args:
            size: 间距大小（"xs", "sm", "md", "lg", "xl"）
            
        Returns:
            int: 间距值（px）
        """
        logger.debug(f"获取间距: {size}")
        
        try:
            spacing = self._config.get("spacing", {})
            value = spacing.get(size)
            
            if value is None:
                logger.warning(f"间距 '{size}' 未找到，使用默认值 16")
                return 16  # 默认中等间距
            
            logger.debug(f"间距 '{size}' = {value}px")
            return int(value)
            
        except Exception as e:
            logger.error(f"获取间距 '{size}' 时发生错误: {e}，使用默认值")
            return 16
    
    def get_radius(self, size: str) -> int:
        """获取圆角半径
        
        Args:
            size: 圆角大小（"sm", "md", "lg", "xl"）
            
        Returns:
            int: 圆角半径（px）
        """
        logger.debug(f"获取圆角: {size}")
        
        try:
            radius = self._config.get("radius", {})
            value = radius.get(size)
            
            if value is None:
                logger.warning(f"圆角 '{size}' 未找到，使用默认值 12")
                return 12  # 默认中等圆角
            
            # 验证圆角半径不能为负数
            if value < 0:
                logger.warning(f"圆角半径不能为负数: {value}，使用默认值 12")
                return 12
            
            logger.debug(f"圆角 '{size}' = {value}px")
            return int(value)
            
        except Exception as e:
            logger.error(f"获取圆角 '{size}' 时发生错误: {e}，使用默认值")
            return 12
    
    def get_shadow(self, shadow_name: str) -> Dict[str, Any]:
        """获取阴影参数
        
        Args:
            shadow_name: 阴影名称（"light", "medium"）
            
        Returns:
            Dict: 阴影参数字典，包含 offset_x, offset_y, blur_radius, color
        """
        logger.debug(f"获取阴影: {shadow_name}")
        
        try:
            shadow = self._config.get("shadow", {})
            shadow_params = shadow.get(shadow_name)
            
            if shadow_params is None:
                logger.warning(f"阴影 '{shadow_name}' 未找到，使用默认值")
                return {
                    "offset_x": 0,
                    "offset_y": 2,
                    "blur_radius": 8,
                    "color": "rgba(0, 0, 0, 0.1)"
                }
            
            logger.debug(f"阴影 '{shadow_name}' = {shadow_params}")
            return shadow_params
            
        except Exception as e:
            logger.error(f"获取阴影 '{shadow_name}' 时发生错误: {e}，使用默认值")
            return {
                "offset_x": 0,
                "offset_y": 2,
                "blur_radius": 8,
                "color": "rgba(0, 0, 0, 0.1)"
            }
    
    def get_animation_duration(self, speed: str) -> int:
        """获取动画持续时间
        
        Args:
            speed: 动画速度（"fast", "normal", "slow"）
            
        Returns:
            int: 持续时间（毫秒）
        """
        logger.debug(f"获取动画持续时间: {speed}")
        
        try:
            animation = self._config.get("animation", {})
            duration = animation.get("duration", {})
            value = duration.get(speed)
            
            if value is None:
                logger.warning(f"动画速度 '{speed}' 未找到，使用默认值 300ms")
                return 300  # 默认标准速度
            
            logger.debug(f"动画速度 '{speed}' = {value}ms")
            return int(value)
            
        except Exception as e:
            logger.error(f"获取动画持续时间 '{speed}' 时发生错误: {e}，使用默认值")
            return 300
    
    def get_font_size(self, text_type: str) -> int:
        """获取字体大小
        
        Args:
            text_type: 文本类型（"hero", "h1", "h2", "h3", "body", "caption"）
            
        Returns:
            int: 字体大小（px）
        """
        logger.debug(f"获取字体大小: {text_type}")
        
        try:
            typography = self._config.get("typography", {})
            font_size = typography.get("font_size", {})
            value = font_size.get(text_type)
            
            if value is None:
                logger.warning(f"字体大小 '{text_type}' 未找到，使用默认值 16")
                return 16  # 默认正文大小
            
            logger.debug(f"字体大小 '{text_type}' = {value}px")
            return int(value)
            
        except Exception as e:
            logger.error(f"获取字体大小 '{text_type}' 时发生错误: {e}，使用默认值")
            return 16
    
    def get_font_weight(self, weight_type: str) -> int:
        """获取字体粗细
        
        Args:
            weight_type: 粗细类型（"regular", "medium", "semibold", "bold"）
            
        Returns:
            int: 字体粗细值
        """
        logger.debug(f"获取字体粗细: {weight_type}")
        
        try:
            typography = self._config.get("typography", {})
            font_weight = typography.get("font_weight", {})
            value = font_weight.get(weight_type)
            
            if value is None:
                logger.warning(f"字体粗细 '{weight_type}' 未找到，使用默认值 400")
                return 400  # 默认常规粗细
            
            logger.debug(f"字体粗细 '{weight_type}' = {value}")
            return int(value)
            
        except Exception as e:
            logger.error(f"获取字体粗细 '{weight_type}' 时发生错误: {e}，使用默认值")
            return 400
    
    def switch_theme(self, theme_name: str):
        """切换主题
        
        Args:
            theme_name: 主题名称（"dark", "light"）
        """
        logger.info(f"请求切换主题: {self._current_theme} -> {theme_name}")
        
        if theme_name not in ["dark", "light"]:
            logger.warning(f"无效的主题名称: {theme_name}，保持当前主题 {self._current_theme}")
            return
        
        old_theme = self._current_theme
        self._current_theme = theme_name
        
        # 清除缓存
        self._clear_cache()
        
        logger.info(f"主题切换成功: {old_theme} -> {theme_name}")
    
    def get_current_theme(self) -> str:
        """获取当前主题名称
        
        Returns:
            str: 当前主题名称（"dark" 或 "light"）
        """
        logger.debug(f"当前主题: {self._current_theme}")
        return self._current_theme
    
    def apply_to_app(self, app: QApplication):
        """应用主题到QApplication
        
        设置应用的调色板和样式表。
        
        Args:
            app: QApplication实例
        """
        logger.info(f"开始应用主题到应用: {self._current_theme}")
        
        try:
            # 创建调色板
            palette = QPalette()
            
            # 设置背景色
            bg_color = QColor(self.get_color("background"))
            palette.setColor(QPalette.Window, bg_color)
            logger.debug(f"设置背景色: {bg_color.name()}")
            
            # 设置文本颜色
            text_color = QColor(self.get_color("text_primary"))
            palette.setColor(QPalette.WindowText, text_color)
            palette.setColor(QPalette.Text, text_color)
            logger.debug(f"设置文本颜色: {text_color.name()}")
            
            # 设置按钮颜色
            button_bg = QColor(self.get_color("card_bg"))
            palette.setColor(QPalette.Button, button_bg)
            palette.setColor(QPalette.ButtonText, text_color)
            logger.debug(f"设置按钮颜色: {button_bg.name()}")
            
            # 设置高亮颜色
            accent_color = QColor(self.get_color("accent"))
            palette.setColor(QPalette.Highlight, accent_color)
            palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
            logger.debug(f"设置高亮颜色: {accent_color.name()}")
            
            # 应用调色板
            app.setPalette(palette)
            logger.debug("调色板应用成功")
            
            # 设置样式表
            stylesheet = f"""
                QWidget {{
                    background-color: {self.get_color("background")};
                    color: {self.get_color("text_primary")};
                    font-size: {self.get_font_size("body")}px;
                }}
                
                QPushButton {{
                    background-color: {self.get_color("card_bg")};
                    color: {self.get_color("text_primary")};
                    border: none;
                    border-radius: {self.get_radius("sm")}px;
                    padding: {self.get_spacing("xs")}px {self.get_spacing("sm")}px;
                }}
                
                QPushButton:hover {{
                    background-color: {self.get_color("card_bg_hover")};
                }}
                
                QPushButton:pressed {{
                    background-color: {self.get_color("accent")};
                }}
            """
            
            app.setStyleSheet(stylesheet)
            logger.debug("样式表应用成功")
            
            logger.info(f"主题应用完成: {self._current_theme}")
            
        except Exception as e:
            logger.error(f"应用主题到应用时发生错误: {e}", exc_info=True)
    
    def reload_config(self) -> bool:
        """重新加载配置文件
        
        Returns:
            bool: 重新加载是否成功
        """
        logger.info(f"重新加载配置文件: {self._config_path}")
        
        # 清除缓存
        self._clear_cache()
        
        start_time = time.time()
        success = self._load_config(self._config_path)
        load_time = (time.time() - start_time) * 1000  # 转换为毫秒
        
        if success:
            logger.info(f"配置文件重新加载成功，加载时间: {load_time:.2f}ms")
        else:
            logger.warning("配置文件重新加载失败")
        return success
    
    def _clear_cache(self):
        """清除配置缓存"""
        self._cache.clear()
        logger.debug("配置缓存已清除")
    
    def enable_cache(self, enabled: bool):
        """启用/禁用配置缓存
        
        Args:
            enabled: 是否启用缓存
        """
        self._cache_enabled = enabled
        if not enabled:
            self._clear_cache()
        logger.info(f"配置缓存: {'启用' if enabled else '禁用'}")
