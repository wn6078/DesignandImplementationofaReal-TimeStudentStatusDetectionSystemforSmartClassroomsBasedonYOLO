"""
ModernNavigationBar - 现代化导航栏

固定在窗口顶部，提供多页面导航和主题切换功能。
采用紫色渐变背景，支持激活状态指示器和悬停动画。
"""

import logging
from typing import Optional, Dict
from PyQt5.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton, QSpacerItem, QSizePolicy
from PyQt5.QtCore import Qt, pyqtSignal, QPropertyAnimation, QEasingCurve, QRect
from PyQt5.QtGui import QPainter, QLinearGradient, QColor, QPainterPath, QFont

# 配置日志
logger = logging.getLogger(__name__)


class NavigationItem(QPushButton):
    """导航项组件
    
    单个导航按钮，支持激活状态和悬停动画。
    """
    
    def __init__(self, name: str, icon: str, label: str, parent: Optional[QWidget] = None):
        """初始化导航项
        
        Args:
            name: 页面名称（用于路由）
            icon: 图标（emoji或字符）
            label: 显示文本
            parent: 父组件
        """
        super().__init__(parent)
        
        self._name = name
        self._icon = icon
        self._label = label
        self._is_active = False
        
        # 设置文本
        self.setText(f"{icon} {label}")
        
        # 设置样式
        self.setFlat(True)
        self.setCursor(Qt.PointingHandCursor)
        
        # 设置字体
        font = QFont()
        font.setPointSize(11)
        font.setWeight(QFont.Medium)
        self.setFont(font)
        
        # 设置固定高度
        self.setFixedHeight(52)
        self.setMinimumWidth(100)
        
        # 应用默认样式
        self._apply_style()
        
        logger.debug(f"创建导航项: {name} - {label}")
    
    def _apply_style(self):
        """应用样式"""
        if self._is_active:
            # 激活状态
            self.setStyleSheet("""
                QPushButton {
                    color: #ffffff;
                    background-color: transparent;
                    border: none;
                    border-bottom: 2px solid #ffffff;
                    padding: 0px 16px;
                }
            """)
        else:
            # 默认状态
            self.setStyleSheet("""
                QPushButton {
                    color: rgba(255, 255, 255, 0.7);
                    background-color: transparent;
                    border: none;
                    padding: 0px 16px;
                }
                QPushButton:hover {
                    color: rgba(255, 255, 255, 0.9);
                    background-color: rgba(255, 255, 255, 0.1);
                    border-radius: 8px;
                }
            """)
    
    def set_active(self, active: bool):
        """设置激活状态
        
        Args:
            active: 是否激活
        """
        self._is_active = active
        self._apply_style()
        logger.debug(f"导航项 {self._name} 激活状态: {active}")
    
    def is_active(self) -> bool:
        """检查是否激活
        
        Returns:
            bool: 是否激活
        """
        return self._is_active
    
    def get_name(self) -> str:
        """获取页面名称
        
        Returns:
            str: 页面名称
        """
        return self._name


class ModernNavigationBar(QWidget):
    """现代化导航栏
    
    固定在窗口顶部，提供多页面导航和主题切换功能。
    
    特性:
    - 紫色渐变背景
    - 激活状态指示器（下划线）
    - 悬停动画效果
    - 主题切换按钮
    - Logo显示
    """
    
    # 信号
    navigation_clicked = pyqtSignal(str)  # 导航点击，参数为页面名称
    theme_toggled = pyqtSignal()          # 主题切换
    
    def __init__(self, parent: Optional[QWidget] = None):
        """初始化导航栏
        
        Args:
            parent: 父组件
        """
        super().__init__(parent)
        
        # 导航项字典
        self._navigation_items: Dict[str, NavigationItem] = {}
        self._active_page = None
        
        # 设置固定高度
        self.setFixedHeight(52)
        
        # 设置UI
        self._setup_ui()
        
        logger.info("ModernNavigationBar初始化完成")
    
    def _setup_ui(self):
        """设置UI结构"""
        # 创建水平布局
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 0, 24, 0)  # 左右24px边距
        layout.setSpacing(8)
        
        # Logo
        self._logo_label = QLabel("🎓")
        logo_font = QFont()
        logo_font.setPointSize(20)
        self._logo_label.setFont(logo_font)
        layout.addWidget(self._logo_label)
        
        # 添加间距
        layout.addSpacing(16)
        
        # 导航项容器（稍后动态添加）
        self._nav_layout = QHBoxLayout()
        self._nav_layout.setSpacing(4)
        layout.addLayout(self._nav_layout)
        
        # 弹性空间
        layout.addStretch()
        
        # 主题切换按钮
        self._theme_button = QPushButton("🌙")
        self._theme_button.setFlat(True)
        self._theme_button.setCursor(Qt.PointingHandCursor)
        self._theme_button.setFixedSize(40, 40)
        self._theme_button.setStyleSheet("""
            QPushButton {
                color: #ffffff;
                background-color: transparent;
                border: none;
                border-radius: 20px;
                font-size: 18px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.1);
            }
        """)
        self._theme_button.clicked.connect(self._on_theme_toggle)
        layout.addWidget(self._theme_button)
        
        logger.debug("导航栏UI设置完成")
    
    def paintEvent(self, event):
        """绘制事件 - 绘制渐变背景
        
        Args:
            event: QPaintEvent
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # 创建紫色渐变
        gradient = QLinearGradient(0, 0, self.width(), 0)
        gradient.setColorAt(0, QColor("#6366f1"))
        gradient.setColorAt(1, QColor("#8b5cf6"))
        
        # 绘制背景
        painter.fillRect(self.rect(), gradient)
        
        # 绘制底部阴影
        shadow_gradient = QLinearGradient(0, self.height() - 4, 0, self.height())
        shadow_gradient.setColorAt(0, QColor(0, 0, 0, 0))
        shadow_gradient.setColorAt(1, QColor(0, 0, 0, 25))
        painter.fillRect(0, self.height() - 4, self.width(), 4, shadow_gradient)
        
        painter.end()
    
    def add_navigation_item(self, name: str, icon: str, label: str):
        """添加导航项
        
        Args:
            name: 页面名称（用于路由）
            icon: 图标（emoji或字符）
            label: 显示文本
        """
        if name in self._navigation_items:
            logger.warning(f"导航项 {name} 已存在，忽略添加")
            return
        
        # 创建导航项
        item = NavigationItem(name, icon, label, self)
        item.clicked.connect(lambda: self._on_navigation_clicked(name))
        
        # 添加到布局
        self._nav_layout.addWidget(item)
        
        # 保存到字典
        self._navigation_items[name] = item
        
        logger.info(f"添加导航项: {name} - {label}")
    
    def remove_navigation_item(self, name: str):
        """移除导航项
        
        Args:
            name: 页面名称
        """
        if name not in self._navigation_items:
            logger.warning(f"导航项 {name} 不存在，忽略移除")
            return
        
        # 获取导航项
        item = self._navigation_items[name]
        
        # 从布局中移除
        self._nav_layout.removeWidget(item)
        
        # 删除组件
        item.deleteLater()
        
        # 从字典中移除
        del self._navigation_items[name]
        
        logger.info(f"移除导航项: {name}")
    
    def set_active_page(self, page_name: str):
        """设置激活页面
        
        Args:
            page_name: 页面名称
        """
        if page_name not in self._navigation_items:
            logger.warning(f"页面 {page_name} 不存在，无法设置激活状态")
            return
        
        # 取消所有导航项的激活状态
        for item in self._navigation_items.values():
            item.set_active(False)
        
        # 设置指定导航项为激活状态
        self._navigation_items[page_name].set_active(True)
        self._active_page = page_name
        
        logger.info(f"设置激活页面: {page_name}")
    
    def get_active_page(self) -> Optional[str]:
        """获取当前激活页面
        
        Returns:
            Optional[str]: 当前激活页面名称，如果没有则返回None
        """
        return self._active_page
    
    def _on_navigation_clicked(self, page_name: str):
        """导航项点击处理
        
        Args:
            page_name: 页面名称
        """
        logger.info(f"导航项点击: {page_name}")
        
        # 设置激活状态
        self.set_active_page(page_name)
        
        # 发出信号
        self.navigation_clicked.emit(page_name)
    
    def _on_theme_toggle(self):
        """主题切换按钮点击处理"""
        logger.info("主题切换按钮点击")
        
        # 切换按钮图标
        current_icon = self._theme_button.text()
        new_icon = "☀️" if current_icon == "🌙" else "🌙"
        self._theme_button.setText(new_icon)
        
        # 发出信号
        self.theme_toggled.emit()
    
    def get_navigation_items(self) -> Dict[str, NavigationItem]:
        """获取所有导航项
        
        Returns:
            Dict[str, NavigationItem]: 导航项字典
        """
        return self._navigation_items.copy()
    
    def has_navigation_item(self, name: str) -> bool:
        """检查是否存在指定导航项
        
        Args:
            name: 页面名称
            
        Returns:
            bool: 是否存在
        """
        return name in self._navigation_items
