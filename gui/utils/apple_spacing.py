"""
Apple风格间距系统

本模块定义了Apple设计语言的间距系统，提供统一的间距规范和计算工具。
基于16px作为基础单位，确保整个UI的间距一致性。

设计参考: design.md 间距系统
需求: requirements.md 需求1.5
验证属性: 属性14（间距系统一致性）
"""

from typing import Union, Tuple


class AppleSpacing:
    """Apple风格间距系统
    
    定义了Apple设计语言的标准间距值，基于16px作为基础单位。
    所有间距值都是8的倍数，确保像素对齐和视觉一致性。
    
    间距级别:
    - XS (8px): 极小间距，用于元素内部的紧密间距
    - SM (16px): 小间距，基础单位，用于卡片间距
    - MD (24px): 中等间距，用于组件间距
    - LG (32px): 大间距，用于区块间距
    - XL (48px): 超大间距，用于页面区域间距
    - XXL (64px): 特大间距，用于页面顶部或特殊区域
    
    使用示例:
        >>> layout.setSpacing(AppleSpacing.SM)  # 设置16px间距
        >>> layout.setContentsMargins(AppleSpacing.MD, AppleSpacing.MD, 
        ...                           AppleSpacing.MD, AppleSpacing.MD)
    """
    
    # 间距常量（单位：像素）
    XS = 8      # 极小间距（元素内部）
    SM = 16     # 小间距（基础单位，卡片间距）
    MD = 24     # 中等间距（组件间距）
    LG = 32     # 大间距（区块间距）
    XL = 48     # 超大间距（页面区域间距）
    XXL = 64    # 特大间距（页面顶部）
    
    @classmethod
    def get_spacing(cls, level: str) -> int:
        """获取指定级别的间距值
        
        Args:
            level: 间距级别，可选值: 'xs', 'sm', 'md', 'lg', 'xl', 'xxl'
        
        Returns:
            对应的间距像素值
        
        Raises:
            ValueError: 如果间距级别无效
        
        示例:
            >>> AppleSpacing.get_spacing('sm')
            16
            >>> AppleSpacing.get_spacing('xl')
            48
        """
        level = level.lower()
        spacing_map = {
            'xs': cls.XS,
            'sm': cls.SM,
            'md': cls.MD,
            'lg': cls.LG,
            'xl': cls.XL,
            'xxl': cls.XXL
        }
        
        if level not in spacing_map:
            raise ValueError(
                f"无效的间距级别: {level}. "
                f"可选值: {', '.join(spacing_map.keys())}"
            )
        
        return spacing_map[level]
    
    @classmethod
    def scale(cls, base_spacing: int, factor: float) -> int:
        """按比例缩放间距值
        
        根据给定的基础间距和缩放因子计算新的间距值。
        结果会四舍五入到最接近的8的倍数，以保持像素对齐。
        
        Args:
            base_spacing: 基础间距值（像素）
            factor: 缩放因子（例如：0.5表示缩小一半，2.0表示放大一倍）
        
        Returns:
            缩放后的间距值（像素），四舍五入到8的倍数
        
        示例:
            >>> AppleSpacing.scale(16, 1.5)
            24
            >>> AppleSpacing.scale(32, 0.5)
            16
        """
        scaled = base_spacing * factor
        # 四舍五入到最接近的8的倍数
        return round(scaled / 8) * 8
    
    @classmethod
    def horizontal_vertical(cls, horizontal: int, vertical: int) -> Tuple[int, int]:
        """创建水平和垂直间距对
        
        用于需要不同水平和垂直间距的场景。
        
        Args:
            horizontal: 水平间距（像素）
            vertical: 垂直间距（像素）
        
        Returns:
            (水平间距, 垂直间距) 元组
        
        示例:
            >>> h, v = AppleSpacing.horizontal_vertical(AppleSpacing.SM, AppleSpacing.MD)
            >>> print(f"水平: {h}px, 垂直: {v}px")
            水平: 16px, 垂直: 24px
        """
        return (horizontal, vertical)
    
    @classmethod
    def margins(cls, top: int, right: int, bottom: int, left: int) -> Tuple[int, int, int, int]:
        """创建四边边距
        
        用于设置QLayout的contentsMargins。
        
        Args:
            top: 顶部边距（像素）
            right: 右侧边距（像素）
            bottom: 底部边距（像素）
            left: 左侧边距（像素）
        
        Returns:
            (左, 顶, 右, 底) 元组，符合Qt的边距顺序
        
        示例:
            >>> margins = AppleSpacing.margins(
            ...     AppleSpacing.MD, AppleSpacing.SM, 
            ...     AppleSpacing.MD, AppleSpacing.SM
            ... )
            >>> layout.setContentsMargins(*margins)
        """
        # Qt使用 (left, top, right, bottom) 顺序
        return (left, top, right, bottom)
    
    @classmethod
    def uniform_margins(cls, spacing: int) -> Tuple[int, int, int, int]:
        """创建统一的四边边距
        
        所有四边使用相同的间距值。
        
        Args:
            spacing: 统一的边距值（像素）
        
        Returns:
            (左, 顶, 右, 底) 元组
        
        示例:
            >>> margins = AppleSpacing.uniform_margins(AppleSpacing.MD)
            >>> layout.setContentsMargins(*margins)
        """
        return (spacing, spacing, spacing, spacing)
    
    @classmethod
    def validate(cls, spacing: int) -> bool:
        """验证间距值是否符合Apple间距系统
        
        检查给定的间距值是否是标准间距值之一（8的倍数）。
        
        Args:
            spacing: 要验证的间距值（像素）
        
        Returns:
            如果是有效的间距值返回True，否则返回False
        
        示例:
            >>> AppleSpacing.validate(16)
            True
            >>> AppleSpacing.validate(15)
            False
        """
        # 检查是否是8的倍数
        if spacing % 8 != 0:
            return False
        
        # 检查是否在合理范围内（0-128px）
        if spacing < 0 or spacing > 128:
            return False
        
        return True
    
    @classmethod
    def nearest_valid(cls, spacing: int) -> int:
        """获取最接近的有效间距值
        
        将任意间距值四舍五入到最接近的8的倍数。
        
        Args:
            spacing: 任意间距值（像素）
        
        Returns:
            最接近的有效间距值（8的倍数）
        
        示例:
            >>> AppleSpacing.nearest_valid(15)
            16
            >>> AppleSpacing.nearest_valid(20)
            24
        """
        return round(spacing / 8) * 8
    
    @classmethod
    def between(cls, level1: str, level2: str, ratio: float = 0.5) -> int:
        """计算两个间距级别之间的中间值
        
        根据给定的比例在两个间距级别之间插值。
        
        Args:
            level1: 第一个间距级别
            level2: 第二个间距级别
            ratio: 插值比例，0.0表示level1，1.0表示level2，默认0.5表示中间值
        
        Returns:
            插值后的间距值（像素），四舍五入到8的倍数
        
        示例:
            >>> AppleSpacing.between('sm', 'md')  # SM和MD的中间值
            16
            >>> AppleSpacing.between('sm', 'lg', 0.5)
            24
        """
        spacing1 = cls.get_spacing(level1)
        spacing2 = cls.get_spacing(level2)
        
        interpolated = spacing1 + (spacing2 - spacing1) * ratio
        return cls.nearest_valid(int(interpolated))


# 便捷函数

def get_card_spacing() -> int:
    """获取卡片间距（标准间距）
    
    Returns:
        卡片间距值（16px）
    """
    return AppleSpacing.SM


def get_component_spacing() -> int:
    """获取组件间距（中等间距）
    
    Returns:
        组件间距值（24px）
    """
    return AppleSpacing.MD


def get_section_spacing() -> int:
    """获取区块间距（大间距）
    
    Returns:
        区块间距值（32px）
    """
    return AppleSpacing.LG


def get_page_margins() -> Tuple[int, int, int, int]:
    """获取页面边距（超大间距）
    
    Returns:
        页面边距元组 (左, 顶, 右, 底)，所有值为48px
    """
    return AppleSpacing.uniform_margins(AppleSpacing.XL)


def create_card_margins() -> Tuple[int, int, int, int]:
    """创建卡片内边距（中等间距）
    
    Returns:
        卡片内边距元组 (左, 顶, 右, 底)，所有值为24px
    """
    return AppleSpacing.uniform_margins(AppleSpacing.MD)


# 导出所有公共接口
__all__ = [
    'AppleSpacing',
    'get_card_spacing',
    'get_component_spacing',
    'get_section_spacing',
    'get_page_margins',
    'create_card_margins',
]
