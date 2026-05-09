"""
ResponsiveLayoutManager - 响应式布局管理器

根据窗口大小自动调整布局模式。
监听窗口大小变化，根据宽度切换布局模式（wide、standard、compact）。
"""

import logging
from typing import Optional
from PyQt5.QtWidgets import QWidget
from PyQt5.QtCore import QObject, QEvent, QSize, pyqtSignal, QTimer

from gui.utils.performance_monitor import get_performance_monitor

# 配置日志
logger = logging.getLogger(__name__)


class ResponsiveLayoutManager(QObject):
    """响应式布局管理器
    
    根据窗口大小自动调整布局。
    监听窗口大小变化事件，根据宽度断点切换布局模式。
    
    布局模式:
    - wide: 宽屏模式 (≥1280px)
    - standard: 标准模式 (1024px-1279px)
    - compact: 紧凑模式 (<1024px)
    """
    
    # 信号
    layout_mode_changed = pyqtSignal(str)  # 布局模式改变信号
    
    # 断点定义
    BREAKPOINT_WIDE = 1280      # 宽屏模式断点
    BREAKPOINT_STANDARD = 1024  # 标准模式断点
    
    # 最小窗口尺寸
    MIN_WIDTH = 800
    MIN_HEIGHT = 600
    
    def __init__(self, parent: QWidget):
        """初始化布局管理器
        
        Args:
            parent: 父窗口（需要监听其大小变化）
        """
        super().__init__(parent)
        self._parent = parent
        self._current_mode = "standard"  # 默认标准模式
        
        # 自定义断点（可选）
        self._breakpoint_wide = self.BREAKPOINT_WIDE
        self._breakpoint_standard = self.BREAKPOINT_STANDARD
        
        # 防抖定时器
        self._resize_debounce_timer = QTimer()
        self._resize_debounce_timer.setSingleShot(True)
        self._resize_debounce_timer.timeout.connect(self._process_resize)
        self._resize_debounce_delay = 100  # 100ms防抖延迟
        self._pending_size: Optional[QSize] = None
        
        # 性能监控
        self._performance_monitor = get_performance_monitor()
        
        # 监听窗口大小变化
        parent.installEventFilter(self)
        
        # 初始化时检查一次窗口大小
        self._on_window_resize(parent.size())
        
        logger.info(f"ResponsiveLayoutManager初始化完成，当前模式: {self._current_mode}")
    
    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        """事件过滤器 - 监听窗口大小变化
        
        Args:
            obj: 事件对象
            event: 事件
            
        Returns:
            bool: 是否处理该事件
        """
        if event.type() == QEvent.Resize:
            # 使用防抖机制，避免频繁触发布局调整
            self._pending_size = event.size()
            self._resize_debounce_timer.stop()
            self._resize_debounce_timer.start(self._resize_debounce_delay)
        
        # 不拦截事件，让其继续传播
        return super().eventFilter(obj, event)
    
    def _process_resize(self):
        """处理防抖后的窗口大小变化"""
        if self._pending_size:
            self._on_window_resize(self._pending_size)
            self._pending_size = None
    
    def _on_window_resize(self, size: QSize):
        """窗口大小改变处理
        
        根据窗口宽度确定布局模式，如果模式改变则发出信号。
        
        Args:
            size: 新的窗口大小
        """
        # 开始性能计时
        self._performance_monitor.start_timing("window_resize")
        
        width = size.width()
        height = size.height()
        
        logger.debug(f"窗口大小改变: {width}x{height}")
        
        # 检查最小尺寸
        if width < self.MIN_WIDTH or height < self.MIN_HEIGHT:
            logger.warning(f"窗口尺寸过小: {width}x{height}，最小尺寸: {self.MIN_WIDTH}x{self.MIN_HEIGHT}")
        
        # 确定布局模式
        if width >= self._breakpoint_wide:
            new_mode = "wide"
        elif width >= self._breakpoint_standard:
            new_mode = "standard"
        else:
            new_mode = "compact"
        
        # 如果模式改变，发出信号
        if new_mode != self._current_mode:
            old_mode = self._current_mode
            self._current_mode = new_mode
            
            logger.info(f"布局模式改变: {old_mode} -> {new_mode} (宽度: {width}px)")
            self.layout_mode_changed.emit(new_mode)
        
        # 结束性能计时
        self._performance_monitor.end_timing("window_resize")
    
    def get_current_mode(self) -> str:
        """获取当前布局模式
        
        Returns:
            str: 当前布局模式 ("wide", "standard", "compact")
        """
        return self._current_mode
    
    def set_breakpoints(self, wide: int, standard: int):
        """设置自定义断点
        
        Args:
            wide: 宽屏模式断点 (px)
            standard: 标准模式断点 (px)
        """
        if wide <= standard:
            logger.warning(f"无效的断点设置: wide({wide}) <= standard({standard})，忽略设置")
            return
        
        self._breakpoint_wide = wide
        self._breakpoint_standard = standard
        
        logger.info(f"更新断点: wide={wide}px, standard={standard}px")
        
        # 重新检查当前窗口大小
        if self._parent:
            self._on_window_resize(self._parent.size())
    
    def get_breakpoints(self) -> tuple:
        """获取当前断点设置
        
        Returns:
            tuple: (wide_breakpoint, standard_breakpoint)
        """
        return (self._breakpoint_wide, self._breakpoint_standard)
    
    def register_component(self, component: QWidget, modes: list):
        """注册组件到特定布局模式
        
        当布局模式不在指定列表中时，组件将被隐藏。
        
        Args:
            component: 要注册的组件
            modes: 组件可见的布局模式列表（如 ["wide", "standard"]）
        """
        def on_mode_changed(mode: str):
            """布局模式改变回调"""
            if mode in modes:
                component.show()
                logger.debug(f"显示组件 {component.__class__.__name__} (模式: {mode})")
            else:
                component.hide()
                logger.debug(f"隐藏组件 {component.__class__.__name__} (模式: {mode})")
        
        # 连接信号
        self.layout_mode_changed.connect(on_mode_changed)
        
        # 立即应用当前模式
        on_mode_changed(self._current_mode)
        
        logger.info(f"注册组件 {component.__class__.__name__} 到模式: {modes}")
    
    def is_wide_mode(self) -> bool:
        """检查是否为宽屏模式
        
        Returns:
            bool: 是否为宽屏模式
        """
        return self._current_mode == "wide"
    
    def is_standard_mode(self) -> bool:
        """检查是否为标准模式
        
        Returns:
            bool: 是否为标准模式
        """
        return self._current_mode == "standard"
    
    def is_compact_mode(self) -> bool:
        """检查是否为紧凑模式
        
        Returns:
            bool: 是否为紧凑模式
        """
        return self._current_mode == "compact"
