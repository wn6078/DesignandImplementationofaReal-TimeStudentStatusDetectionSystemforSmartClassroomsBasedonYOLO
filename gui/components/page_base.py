"""
PageBase - 页面基类

提供页面通用功能和生命周期管理。
所有页面组件的基类，统一页面接口和行为。
"""

import logging
from typing import Optional
from PyQt5.QtWidgets import QWidget

# 配置日志
logger = logging.getLogger(__name__)


class PageBase(QWidget):
    """页面基类
    
    所有页面的基类，提供通用功能和接口。
    
    特性:
    - 页面生命周期管理（激活/停用）
    - 响应式布局支持
    - 主题切换支持
    - 统一的页面接口
    
    子类应该重写:
    - on_page_activated(): 页面激活时的处理
    - on_page_deactivated(): 页面停用时的处理
    - apply_layout_mode(): 应用布局模式
    - on_theme_changed(): 主题改变时的处理
    """
    
    def __init__(self, parent: Optional[QWidget] = None):
        """初始化页面
        
        Args:
            parent: 父组件
        """
        super().__init__(parent)
        
        # 页面状态
        self._is_active = False
        self._layout_mode = "standard"  # 默认标准模式
        
        logger.debug(f"创建页面: {self.__class__.__name__}")
    
    def on_page_activated(self):
        """页面激活时调用
        
        当页面被切换到前台时调用。
        子类可以重写此方法以执行特定的激活逻辑，如：
        - 开始数据更新
        - 启动定时器
        - 刷新显示内容
        """
        self._is_active = True
        logger.info(f"页面激活: {self.__class__.__name__}")
    
    def on_page_deactivated(self):
        """页面停用时调用
        
        当页面被切换到后台时调用。
        子类可以重写此方法以执行特定的停用逻辑，如：
        - 停止数据更新
        - 停止定时器
        - 清理资源
        """
        self._is_active = False
        logger.info(f"页面停用: {self.__class__.__name__}")
    
    def apply_layout_mode(self, mode: str):
        """应用布局模式
        
        当窗口大小改变导致布局模式切换时调用。
        子类必须实现此方法以调整布局。
        
        Args:
            mode: 布局模式 ("wide", "standard", "compact")
        """
        self._layout_mode = mode
        logger.info(f"应用布局模式: {self.__class__.__name__} -> {mode}")
        
        # 子类应该重写此方法以实现具体的布局调整
        # 例如：
        # if mode == "wide":
        #     # 宽屏布局：组件水平排列
        # elif mode == "standard":
        #     # 标准布局：部分组件垂直排列
        # elif mode == "compact":
        #     # 紧凑布局：所有组件垂直排列
    
    def on_theme_changed(self, theme_name: str):
        """主题改变时调用
        
        当全局主题切换时调用。
        子类可以重写此方法以更新组件样式。
        
        Args:
            theme_name: 主题名称 ("dark", "light")
        """
        logger.info(f"主题改变: {self.__class__.__name__} -> {theme_name}")
        
        # 子类应该重写此方法以实现具体的主题更新
        # 例如：
        # if theme_name == "dark":
        #     # 应用深色主题样式
        # elif theme_name == "light":
        #     # 应用浅色主题样式
    
    def is_active(self) -> bool:
        """检查页面是否激活
        
        Returns:
            bool: 页面是否处于激活状态
        """
        return self._is_active
    
    def get_layout_mode(self) -> str:
        """获取当前布局模式
        
        Returns:
            str: 当前布局模式 ("wide", "standard", "compact")
        """
        return self._layout_mode
    
    def get_page_name(self) -> str:
        """获取页面名称
        
        默认返回类名，子类可以重写以提供自定义名称。
        
        Returns:
            str: 页面名称
        """
        return self.__class__.__name__
