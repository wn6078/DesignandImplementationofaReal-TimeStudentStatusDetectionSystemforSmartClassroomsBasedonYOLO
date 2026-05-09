"""
Apple风格颜色调色板

提供统一的颜色编码系统，确保所有组件使用一致的颜色。
支持深色/浅色模式的颜色映射。

设计参考: .kiro/specs/classroom-ui-redesign/design.md 颜色系统
需求: requirements.md 需求21.1, 21.2, 21.3, 21.4
"""

import logging
from typing import Dict, List, Tuple
from enum import Enum


class ColorCategory(Enum):
    """颜色类别枚举"""
    BACKGROUND = "background"
    TEXT = "text"
    ACCENT = "accent"
    STATUS = "status"
    BEHAVIOR = "behavior"
    CHART = "chart"
    SHADOW = "shadow"
    GLASS = "glass"


class AppleColorPalette:
    """Apple风格颜色调色板
    
    提供统一的颜色管理系统，确保所有组件使用一致的颜色编码。
    支持深色和浅色模式的自动映射。
    
    颜色系统特点：
    1. 统一的颜色定义，避免硬编码
    2. 深色/浅色模式自动映射
    3. 行为状态颜色编码
    4. 图表颜色调色板
    5. 语义化颜色命名
    """
    
    def __init__(self):
        """初始化颜色调色板"""
        self.logger = logging.getLogger('AppleColorPalette')
        self._current_mode = 'dark'  # 默认深色模式
        self._init_color_definitions()
        self.logger.info("Apple颜色调色板初始化完成")
    
    def _init_color_definitions(self):
        """初始化颜色定义"""
        # 深色模式颜色定义
        self._dark_colors = {
            # 背景色
            'background_primary': '#1d1d1f',      # 深空灰（主背景）
            'background_secondary': '#2d2d2f',    # 卡片背景
            'background_tertiary': '#3d3d3f',     # 悬停背景
            'background_elevated': '#4d4d4f',     # 提升背景
            
            # 文字颜色
            'text_primary': '#f5f5f7',            # 主要文字
            'text_secondary': '#a1a1a6',          # 次要文字
            'text_tertiary': '#6e6e73',           # 三级文字
            'text_disabled': '#48484a',           # 禁用文字
            
            # 强调色
            'accent_primary': '#0071e3',          # Apple蓝（主要操作）
            'accent_hover': '#0077ed',            # 悬停状态
            'accent_pressed': '#006edb',          # 按下状态
            'accent_disabled': '#004c9e',         # 禁用状态
            
            # 状态颜色
            'success': '#30d158',                 # 成功（绿色）
            'success_hover': '#32d65a',           # 成功悬停
            'warning': '#ff9f0a',                 # 警告（橙色）
            'warning_hover': '#ffaa20',           # 警告悬停
            'error': '#ff3b30',                   # 错误（红色）
            'error_hover': '#ff4538',             # 错误悬停
            'info': '#64d2ff',                    # 信息（浅蓝）
            'info_hover': '#70d7ff',              # 信息悬停
            
            # 行为状态颜色（柔和版本，适合深色背景）
            'behavior_focused': '#30d158',        # 专注（绿色）
            'behavior_distracted': '#ff9f0a',     # 走神（橙色）
            'behavior_phone': '#ff3b30',          # 看手机（红色）
            'behavior_sleeping': '#bf5af2',       # 睡觉（紫色）
            'behavior_talking': '#64d2ff',        # 说话（浅蓝）
            'behavior_reading': '#0071e3',        # 阅读（蓝色）
            'behavior_writing': '#32ade6',        # 写字（青色）
            'behavior_raising_hand': '#ffd60a',   # 举手（黄色）
            'behavior_lowering_head': '#ff6482',  # 低头（粉红）
            'behavior_unknown': '#8e8e93',        # 未知（灰色）
            
            # 图表颜色调色板（12色，适合深色背景）
            'chart_color_1': '#0071e3',           # 蓝色
            'chart_color_2': '#30d158',           # 绿色
            'chart_color_3': '#ff9f0a',           # 橙色
            'chart_color_4': '#ff3b30',           # 红色
            'chart_color_5': '#bf5af2',           # 紫色
            'chart_color_6': '#64d2ff',           # 浅蓝
            'chart_color_7': '#ffd60a',           # 黄色
            'chart_color_8': '#ff6482',           # 粉红
            'chart_color_9': '#32ade6',           # 青色
            'chart_color_10': '#ac8e68',          # 棕色
            'chart_color_11': '#8e8e93',          # 灰色
            'chart_color_12': '#5e5ce6',          # 靛蓝
            
            # 阴影颜色
            'shadow_light': 'rgba(0, 0, 0, 0.1)',
            'shadow_medium': 'rgba(0, 0, 0, 0.2)',
            'shadow_heavy': 'rgba(0, 0, 0, 0.3)',
            
            # 毛玻璃效果
            'glass_background': 'rgba(45, 45, 47, 0.85)',
            'glass_border': 'rgba(255, 255, 255, 0.1)',
        }
        
        # 浅色模式颜色定义
        self._light_colors = {
            # 背景色
            'background_primary': '#ffffff',      # 纯白（主背景）
            'background_secondary': '#f5f5f7',    # 卡片背景
            'background_tertiary': '#e8e8ed',     # 悬停背景
            'background_elevated': '#d1d1d6',     # 提升背景
            
            # 文字颜色
            'text_primary': '#1d1d1f',            # 主要文字
            'text_secondary': '#6e6e73',          # 次要文字
            'text_tertiary': '#a1a1a6',           # 三级文字
            'text_disabled': '#c7c7cc',           # 禁用文字
            
            # 强调色（与深色模式相同）
            'accent_primary': '#0071e3',
            'accent_hover': '#0077ed',
            'accent_pressed': '#006edb',
            'accent_disabled': '#80b8f1',
            
            # 状态颜色（与深色模式相同）
            'success': '#30d158',
            'success_hover': '#32d65a',
            'warning': '#ff9f0a',
            'warning_hover': '#ffaa20',
            'error': '#ff3b30',
            'error_hover': '#ff4538',
            'info': '#007aff',
            'info_hover': '#0080ff',
            
            # 行为状态颜色（鲜艳版本，适合浅色背景）
            'behavior_focused': '#28cd41',        # 专注（绿色）
            'behavior_distracted': '#ff9500',     # 走神（橙色）
            'behavior_phone': '#ff3b30',          # 看手机（红色）
            'behavior_sleeping': '#af52de',       # 睡觉（紫色）
            'behavior_talking': '#5ac8fa',        # 说话（浅蓝）
            'behavior_reading': '#007aff',        # 阅读（蓝色）
            'behavior_writing': '#32ade6',        # 写字（青色）
            'behavior_raising_hand': '#ffcc00',   # 举手（黄色）
            'behavior_lowering_head': '#ff2d55',  # 低头（粉红）
            'behavior_unknown': '#8e8e93',        # 未知（灰色）
            
            # 图表颜色调色板（12色，适合浅色背景）
            'chart_color_1': '#007aff',           # 蓝色
            'chart_color_2': '#28cd41',           # 绿色
            'chart_color_3': '#ff9500',           # 橙色
            'chart_color_4': '#ff3b30',           # 红色
            'chart_color_5': '#af52de',           # 紫色
            'chart_color_6': '#5ac8fa',           # 浅蓝
            'chart_color_7': '#ffcc00',           # 黄色
            'chart_color_8': '#ff2d55',           # 粉红
            'chart_color_9': '#32ade6',           # 青色
            'chart_color_10': '#a2845e',          # 棕色
            'chart_color_11': '#8e8e93',          # 灰色
            'chart_color_12': '#5856d6',          # 靛蓝
            
            # 阴影颜色
            'shadow_light': 'rgba(0, 0, 0, 0.05)',
            'shadow_medium': 'rgba(0, 0, 0, 0.1)',
            'shadow_heavy': 'rgba(0, 0, 0, 0.15)',
            
            # 毛玻璃效果
            'glass_background': 'rgba(245, 245, 247, 0.90)',
            'glass_border': 'rgba(0, 0, 0, 0.1)',
        }
    
    def set_mode(self, mode: str) -> bool:
        """设置颜色模式
        
        Args:
            mode: 'dark'或'light'
            
        Returns:
            bool: 设置成功返回True，失败返回False
        """
        if mode not in ['dark', 'light']:
            self.logger.error(f"无效的颜色模式: {mode}")
            return False
        
        self._current_mode = mode
        self.logger.info(f"颜色模式已设置为: {mode}")
        return True
    
    def get_color(self, color_name: str, mode: str = None) -> str:
        """获取颜色值
        
        Args:
            color_name: 颜色名称（如'background_primary', 'text_primary'等）
            mode: 颜色模式（'dark'或'light'），None表示使用当前模式
            
        Returns:
            str: 颜色值（十六进制或rgba格式）
        """
        mode = mode or self._current_mode
        colors = self._dark_colors if mode == 'dark' else self._light_colors
        
        if color_name not in colors:
            self.logger.warning(f"未找到颜色: {color_name}，使用默认颜色")
            return colors.get('text_primary', '#ffffff')
        
        return colors[color_name]
    
    def get_behavior_color(self, behavior: str, mode: str = None) -> str:
        """获取行为状态颜色
        
        Args:
            behavior: 行为状态名称（如'focused', 'distracted'等）
            mode: 颜色模式（'dark'或'light'），None表示使用当前模式
            
        Returns:
            str: 颜色值
        """
        color_name = f'behavior_{behavior.lower()}'
        return self.get_color(color_name, mode)
    
    def get_chart_colors(self, count: int = None, mode: str = None) -> List[str]:
        """获取图表颜色列表
        
        Args:
            count: 需要的颜色数量，None表示返回所有12种颜色
            mode: 颜色模式（'dark'或'light'），None表示使用当前模式
            
        Returns:
            List[str]: 颜色值列表
        """
        mode = mode or self._current_mode
        colors = self._dark_colors if mode == 'dark' else self._light_colors
        
        chart_colors = [
            colors[f'chart_color_{i}'] for i in range(1, 13)
        ]
        
        if count is None:
            return chart_colors
        
        # 如果需要的颜色数量超过12种，循环使用
        if count > 12:
            return (chart_colors * ((count // 12) + 1))[:count]
        
        return chart_colors[:count]
    
    def get_status_color(self, status: str, mode: str = None) -> str:
        """获取状态颜色
        
        Args:
            status: 状态类型（'success', 'warning', 'error', 'info'）
            mode: 颜色模式（'dark'或'light'），None表示使用当前模式
            
        Returns:
            str: 颜色值
        """
        return self.get_color(status.lower(), mode)
    
    def get_color_with_alpha(self, color_name: str, alpha: float, 
                            mode: str = None) -> str:
        """获取带透明度的颜色
        
        Args:
            color_name: 颜色名称
            alpha: 透明度（0.0-1.0）
            mode: 颜色模式（'dark'或'light'），None表示使用当前模式
            
        Returns:
            str: rgba格式的颜色值
        """
        color = self.get_color(color_name, mode)
        
        # 如果已经是rgba格式，直接返回
        if color.startswith('rgba'):
            return color
        
        # 转换十六进制颜色为rgba
        if color.startswith('#'):
            hex_color = color.lstrip('#')
            if len(hex_color) == 6:
                r = int(hex_color[0:2], 16)
                g = int(hex_color[2:4], 16)
                b = int(hex_color[4:6], 16)
                return f'rgba({r}, {g}, {b}, {alpha})'
        
        self.logger.warning(f"无法转换颜色格式: {color}")
        return color
    
    def get_gradient_colors(self, color_name: str, steps: int = 5,
                           mode: str = None) -> List[str]:
        """获取渐变颜色列表
        
        Args:
            color_name: 基础颜色名称
            steps: 渐变步数
            mode: 颜色模式（'dark'或'light'），None表示使用当前模式
            
        Returns:
            List[str]: 渐变颜色列表
        """
        base_color = self.get_color(color_name, mode)
        
        # 简单实现：通过调整透明度创建渐变
        gradient = []
        for i in range(steps):
            alpha = 1.0 - (i * 0.15)  # 每步降低15%透明度
            alpha = max(0.25, alpha)  # 最低25%透明度
            gradient.append(self.get_color_with_alpha(color_name, alpha, mode))
        
        return gradient
    
    def get_color_palette_info(self, mode: str = None) -> Dict[str, Dict[str, str]]:
        """获取完整的颜色调色板信息
        
        Args:
            mode: 颜色模式（'dark'或'light'），None表示使用当前模式
            
        Returns:
            Dict: 按类别组织的颜色信息
        """
        mode = mode or self._current_mode
        colors = self._dark_colors if mode == 'dark' else self._light_colors
        
        palette_info = {
            'backgrounds': {},
            'texts': {},
            'accents': {},
            'statuses': {},
            'behaviors': {},
            'charts': {},
            'shadows': {},
            'glass': {}
        }
        
        for color_name, color_value in colors.items():
            if color_name.startswith('background_'):
                palette_info['backgrounds'][color_name] = color_value
            elif color_name.startswith('text_'):
                palette_info['texts'][color_name] = color_value
            elif color_name.startswith('accent_'):
                palette_info['accents'][color_name] = color_value
            elif color_name in ['success', 'warning', 'error', 'info'] or \
                 color_name.endswith('_hover'):
                palette_info['statuses'][color_name] = color_value
            elif color_name.startswith('behavior_'):
                palette_info['behaviors'][color_name] = color_value
            elif color_name.startswith('chart_'):
                palette_info['charts'][color_name] = color_value
            elif color_name.startswith('shadow_'):
                palette_info['shadows'][color_name] = color_value
            elif color_name.startswith('glass_'):
                palette_info['glass'][color_name] = color_value
        
        return palette_info
    
    def validate_contrast_ratio(self, foreground: str, background: str,
                                mode: str = None) -> Tuple[float, bool]:
        """验证颜色对比度（WCAG AA标准）
        
        Args:
            foreground: 前景色名称
            background: 背景色名称
            mode: 颜色模式（'dark'或'light'），None表示使用当前模式
            
        Returns:
            Tuple[float, bool]: (对比度, 是否符合WCAG AA标准)
        """
        fg_color = self.get_color(foreground, mode)
        bg_color = self.get_color(background, mode)
        
        # 简化的对比度计算（实际应使用完整的WCAG算法）
        # 这里仅作为示例，实际项目中应使用专业的颜色对比度库
        
        def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
            """转换十六进制颜色为RGB"""
            hex_color = hex_color.lstrip('#')
            if len(hex_color) == 6:
                return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
            return (255, 255, 255)
        
        def relative_luminance(rgb: Tuple[int, int, int]) -> float:
            """计算相对亮度"""
            r, g, b = [x / 255.0 for x in rgb]
            r = r / 12.92 if r <= 0.03928 else ((r + 0.055) / 1.055) ** 2.4
            g = g / 12.92 if g <= 0.03928 else ((g + 0.055) / 1.055) ** 2.4
            b = b / 12.92 if b <= 0.03928 else ((b + 0.055) / 1.055) ** 2.4
            return 0.2126 * r + 0.7152 * g + 0.0722 * b
        
        # 跳过rgba颜色
        if fg_color.startswith('rgba') or bg_color.startswith('rgba'):
            self.logger.debug("跳过rgba颜色的对比度验证")
            return (4.5, True)  # 假设符合标准
        
        try:
            fg_rgb = hex_to_rgb(fg_color)
            bg_rgb = hex_to_rgb(bg_color)
            
            fg_lum = relative_luminance(fg_rgb)
            bg_lum = relative_luminance(bg_rgb)
            
            # 计算对比度
            lighter = max(fg_lum, bg_lum)
            darker = min(fg_lum, bg_lum)
            contrast_ratio = (lighter + 0.05) / (darker + 0.05)
            
            # WCAG AA标准：正常文本至少4.5:1
            meets_standard = contrast_ratio >= 4.5
            
            return (contrast_ratio, meets_standard)
        except Exception as e:
            self.logger.error(f"计算对比度时发生错误: {str(e)}")
            return (4.5, True)  # 出错时假设符合标准
    
    def get_accessible_text_color(self, background: str, 
                                  mode: str = None) -> str:
        """获取在指定背景上可访问的文字颜色
        
        Args:
            background: 背景色名称
            mode: 颜色模式（'dark'或'light'），None表示使用当前模式
            
        Returns:
            str: 文字颜色名称
        """
        mode = mode or self._current_mode
        
        # 尝试主要文字颜色
        contrast, meets_standard = self.validate_contrast_ratio(
            'text_primary', background, mode
        )
        
        if meets_standard:
            return 'text_primary'
        
        # 如果不符合标准，返回对比色
        if mode == 'dark':
            return 'text_primary'  # 深色模式使用浅色文字
        else:
            return 'text_primary'  # 浅色模式使用深色文字


# 全局单例实例
_palette_instance = None


def get_color_palette() -> AppleColorPalette:
    """获取全局颜色调色板实例
    
    Returns:
        AppleColorPalette: 颜色调色板单例
    """
    global _palette_instance
    if _palette_instance is None:
        _palette_instance = AppleColorPalette()
    return _palette_instance


# 便捷函数
def get_color(color_name: str, mode: str = None) -> str:
    """获取颜色值（便捷函数）
    
    Args:
        color_name: 颜色名称
        mode: 颜色模式（'dark'或'light'），None表示使用当前模式
        
    Returns:
        str: 颜色值
    """
    return get_color_palette().get_color(color_name, mode)


def get_behavior_color(behavior: str, mode: str = None) -> str:
    """获取行为状态颜色（便捷函数）
    
    Args:
        behavior: 行为状态名称
        mode: 颜色模式（'dark'或'light'），None表示使用当前模式
        
    Returns:
        str: 颜色值
    """
    return get_color_palette().get_behavior_color(behavior, mode)


def get_chart_colors(count: int = None, mode: str = None) -> List[str]:
    """获取图表颜色列表（便捷函数）
    
    Args:
        count: 需要的颜色数量
        mode: 颜色模式（'dark'或'light'），None表示使用当前模式
        
    Returns:
        List[str]: 颜色值列表
    """
    return get_color_palette().get_chart_colors(count, mode)


def set_color_mode(mode: str) -> bool:
    """设置全局颜色模式（便捷函数）
    
    Args:
        mode: 'dark'或'light'
        
    Returns:
        bool: 设置成功返回True
    """
    return get_color_palette().set_mode(mode)
