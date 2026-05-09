"""
布局管理器模块

负责根据窗口大小动态调整布局模式，实现响应式设计。
"""

import logging
from enum import Enum
from typing import Optional
from PyQt5.QtCore import QObject, pyqtSignal


class LayoutMode(Enum):
    """布局模式枚举
    
    定义三种布局模式，对应不同的窗口宽度范围：
    - WIDE: 宽屏模式 (≥1400px) - 三列布局，所有组件并排显示
    - STANDARD: 标准模式 (1000-1399px) - 两列布局，部分组件堆叠
    - COMPACT: 紧凑模式 (<1000px) - 单列布局，所有组件垂直堆叠
    """
    WIDE = "wide"
    STANDARD = "standard"
    COMPACT = "compact"


class LayoutManager(QObject):
    """布局管理器 - 根据窗口大小动态调整布局模式
    
    该管理器监听窗口大小变化，根据窗口宽度自动选择合适的布局模式，
    并通过信号通知其他组件进行相应的布局调整。
    
    布局模式映射规则：
    - 窗口宽度 ≥ 1400px: WIDE (宽屏模式)
    - 1000px ≤ 窗口宽度 < 1400px: STANDARD (标准模式)
    - 窗口宽度 < 1000px: COMPACT (紧凑模式)
    
    Signals:
        layout_mode_changed: 布局模式改变时发出，参数为新的LayoutMode
    """
    
    # 信号：布局模式改变
    layout_mode_changed = pyqtSignal(LayoutMode)
    
    # 布局模式阈值常量
    WIDE_THRESHOLD = 1400      # 宽屏模式最小宽度
    STANDARD_THRESHOLD = 1000  # 标准模式最小宽度
    
    def __init__(self):
        """初始化布局管理器"""
        super().__init__()
        self.logger = logging.getLogger('LayoutManager')
        self._current_mode: Optional[LayoutMode] = None
        self.logger.info("布局管理器初始化完成")
    
    def get_current_mode(self) -> Optional[LayoutMode]:
        """获取当前布局模式
        
        Returns:
            Optional[LayoutMode]: 当前布局模式，如果尚未设置则返回None
        """
        return self._current_mode
    
    def calculate_layout_mode(self, width: int) -> LayoutMode:
        """根据窗口宽度计算应使用的布局模式
        
        根据预定义的阈值，将窗口宽度映射到对应的布局模式：
        - width ≥ 1400: WIDE
        - 1000 ≤ width < 1400: STANDARD
        - width < 1000: COMPACT
        
        Args:
            width: 窗口宽度（像素）
            
        Returns:
            LayoutMode: 计算得出的布局模式
        """
        if width >= self.WIDE_THRESHOLD:
            return LayoutMode.WIDE
        elif width >= self.STANDARD_THRESHOLD:
            return LayoutMode.STANDARD
        else:
            return LayoutMode.COMPACT
    
    def apply_layout_mode(self, mode: LayoutMode) -> None:
        """应用指定的布局模式
        
        如果新模式与当前模式不同，则更新当前模式并发出信号通知。
        
        Args:
            mode: 要应用的布局模式
        """
        if self._current_mode != mode:
            old_mode = self._current_mode
            self._current_mode = mode
            
            self.logger.info(f"布局模式切换: {old_mode} -> {mode.value}")
            
            # 发出布局模式改变信号
            self.layout_mode_changed.emit(mode)
    
    def update_layout_for_width(self, width: int) -> None:
        """根据窗口宽度更新布局模式
        
        这是一个便捷方法，结合了calculate_layout_mode和apply_layout_mode。
        通常在窗口大小改变事件中调用此方法。
        
        Args:
            width: 窗口宽度（像素）
        """
        new_mode = self.calculate_layout_mode(width)
        self.apply_layout_mode(new_mode)
        
        self.logger.debug(f"窗口宽度: {width}px, 布局模式: {new_mode.value}")
