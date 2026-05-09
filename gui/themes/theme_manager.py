"""
主题管理器模块

负责加载和应用QSS样式表主题，支持主题切换动画。
"""

import os
import logging
from typing import List, Optional, Dict
from PyQt5.QtWidgets import QApplication, QGraphicsOpacityEffect
from PyQt5.QtCore import QFile, QTextStream, QIODevice, QPropertyAnimation, QEasingCurve, QObject, pyqtSignal


class ThemeManager(QObject):
    """主题管理器 - 负责加载和应用界面主题
    
    支持主题切换动画，提供Elegant Light和Dark Professional两种内置主题。
    
    Signals:
        theme_applied: 主题应用完成时发出，参数为主题名称
    """
    
    # 信号：主题应用完成
    theme_applied = pyqtSignal(str)
    
    # 内置主题定义
    BUILTIN_THEMES = {
        'elegant_light': {
            'name': 'Elegant Light',
            'description': '优雅浅色主题',
            'primary_color': '#667eea',
            'secondary_color': '#764ba2',
            'background': '#f5f7fa',
            'card_background': '#ffffff',
            'text_color': '#2c3e50',
            'border_color': '#e0e6ed',
        },
        'dark_professional': {
            'name': 'Dark Professional',
            'description': '专业深色主题',
            'primary_color': '#667eea',
            'secondary_color': '#764ba2',
            'background': '#1e1e1e',
            'card_background': '#2d2d2d',
            'text_color': '#e0e0e0',
            'border_color': '#3d3d3d',
        }
    }
    
    def __init__(self, theme_dir: str = "gui/themes"):
        """初始化主题管理器
        
        Args:
            theme_dir: 主题文件目录路径，默认为 "gui/themes"
        """
        super().__init__()
        self.theme_dir = theme_dir
        self.logger = logging.getLogger('ThemeManager')
        self.current_theme = None
        self._animation_enabled = True
        self._animation_duration = 300  # 毫秒
        
        # 确保主题目录存在
        if not os.path.exists(theme_dir):
            try:
                os.makedirs(theme_dir, exist_ok=True)
                self.logger.info(f"创建主题目录: {theme_dir}")
            except Exception as e:
                self.logger.error(f"无法创建主题目录 {theme_dir}: {str(e)}")
        
        # 生成内置主题QSS文件
        self._generate_builtin_themes()
    
    def load_theme(self, theme_name: str, animate: bool = None) -> bool:
        """加载指定主题
        
        从QSS文件加载样式表并应用到应用程序。
        支持主题切换动画（淡入淡出效果）。
        
        Args:
            theme_name: 主题名称（不含.qss扩展名）
            animate: 是否使用动画，None表示使用默认设置
            
        Returns:
            bool: 加载成功返回True，失败返回False
        """
        try:
            # 构建QSS文件路径
            qss_path = os.path.join(self.theme_dir, f"{theme_name}.qss")
            
            # 检查文件是否存在
            if not os.path.exists(qss_path):
                self.logger.error(f"主题文件不存在: {qss_path}")
                return False
            
            # 使用QFile读取文件
            qss_file = QFile(qss_path)
            
            if not qss_file.open(QIODevice.ReadOnly | QIODevice.Text):
                self.logger.error(f"无法打开主题文件: {qss_path}")
                return False
            
            # 读取样式表内容
            text_stream = QTextStream(qss_file)
            text_stream.setCodec("UTF-8")  # 确保正确处理中文
            style_sheet = text_stream.readAll()
            qss_file.close()
            
            # 应用样式表
            app = QApplication.instance()
            if app is None:
                self.logger.error("QApplication实例不存在，无法应用主题")
                return False
            
            # 确定是否使用动画
            use_animation = animate if animate is not None else self._animation_enabled
            
            if use_animation and self.current_theme is not None:
                # 使用动画切换主题
                self._apply_theme_with_animation(app, style_sheet)
            else:
                # 直接应用主题
                self.apply_theme(app, style_sheet)
            
            self.current_theme = theme_name
            
            # 发出主题应用完成信号
            self.theme_applied.emit(theme_name)
            
            self.logger.info(f"主题 '{theme_name}' 加载成功")
            return True
            
        except Exception as e:
            self.logger.error(f"加载主题 '{theme_name}' 时发生错误: {str(e)}", exc_info=True)
            return False
    
    def _apply_theme_with_animation(self, app: QApplication, style_sheet: str) -> None:
        """使用动画效果应用主题
        
        通过淡入淡出动画实现平滑的主题切换效果。
        
        Args:
            app: QApplication实例
            style_sheet: QSS样式表内容
        """
        try:
            # 获取主窗口
            main_window = None
            for widget in app.topLevelWidgets():
                if widget.isWindow() and widget.isVisible():
                    main_window = widget
                    break
            
            if main_window is None:
                # 没有找到主窗口，直接应用主题
                self.apply_theme(app, style_sheet)
                return
            
            # 创建透明度效果
            opacity_effect = QGraphicsOpacityEffect(main_window)
            main_window.setGraphicsEffect(opacity_effect)
            
            # 创建淡出动画
            fade_out = QPropertyAnimation(opacity_effect, b"opacity")
            fade_out.setDuration(self._animation_duration // 2)
            fade_out.setStartValue(1.0)
            fade_out.setEndValue(0.0)
            fade_out.setEasingCurve(QEasingCurve.InOutQuad)
            
            # 创建淡入动画
            fade_in = QPropertyAnimation(opacity_effect, b"opacity")
            fade_in.setDuration(self._animation_duration // 2)
            fade_in.setStartValue(0.0)
            fade_in.setEndValue(1.0)
            fade_in.setEasingCurve(QEasingCurve.InOutQuad)
            
            # 在淡出完成后应用新主题并开始淡入
            def on_fade_out_finished():
                self.apply_theme(app, style_sheet)
                fade_in.start()
            
            # 在淡入完成后移除透明度效果
            def on_fade_in_finished():
                main_window.setGraphicsEffect(None)
            
            fade_out.finished.connect(on_fade_out_finished)
            fade_in.finished.connect(on_fade_in_finished)
            
            # 开始淡出动画
            fade_out.start()
            
            self.logger.debug(f"使用动画切换主题，持续时间: {self._animation_duration}ms")
            
        except Exception as e:
            self.logger.error(f"应用主题动画时发生错误: {str(e)}", exc_info=True)
            # 出错时直接应用主题
            self.apply_theme(app, style_sheet)
    
    def apply_theme(self, app: QApplication, style_sheet: str) -> None:
        """应用样式表到应用程序
        
        Args:
            app: QApplication实例
            style_sheet: QSS样式表内容
        """
        try:
            app.setStyleSheet(style_sheet)
            self.logger.debug("样式表已应用到应用程序")
        except Exception as e:
            self.logger.error(f"应用样式表时发生错误: {str(e)}", exc_info=True)
    
    def get_available_themes(self) -> List[str]:
        """获取可用主题列表
        
        扫描主题目录，返回所有可用的主题名称（不含扩展名）。
        
        Returns:
            List[str]: 主题名称列表
        """
        themes = []
        
        try:
            if not os.path.exists(self.theme_dir):
                self.logger.warning(f"主题目录不存在: {self.theme_dir}")
                return themes
            
            # 遍历主题目录，查找所有.qss文件
            for filename in os.listdir(self.theme_dir):
                if filename.endswith('.qss'):
                    # 移除.qss扩展名
                    theme_name = filename[:-4]
                    themes.append(theme_name)
            
            self.logger.debug(f"找到 {len(themes)} 个可用主题: {themes}")
            
        except Exception as e:
            self.logger.error(f"扫描主题目录时发生错误: {str(e)}", exc_info=True)
        
        return themes
    
    def get_current_theme(self) -> Optional[str]:
        """获取当前应用的主题名称
        
        Returns:
            Optional[str]: 当前主题名称，如果没有加载主题则返回None
        """
        return self.current_theme

    
    def _generate_builtin_themes(self) -> None:
        """生成内置主题的QSS文件"""
        try:
            # 生成Elegant Light主题
            self._generate_elegant_light_theme()
            
            # 生成Dark Professional主题
            self._generate_dark_professional_theme()
            
            self.logger.info("内置主题生成完成")
        except Exception as e:
            self.logger.error(f"生成内置主题时发生错误: {str(e)}", exc_info=True)
    
    def _generate_elegant_light_theme(self) -> None:
        """生成Elegant Light主题QSS文件"""
        theme = self.BUILTIN_THEMES['elegant_light']
        qss_content = f"""
/* Elegant Light Theme - 优雅浅色主题 */

/* 全局样式 */
QWidget {{
    background-color: {theme['background']};
    color: {theme['text_color']};
    font-family: "Microsoft YaHei", "Segoe UI", Arial, sans-serif;
    font-size: 14px;
}}

/* 主窗口 */
QMainWindow {{
    background-color: {theme['background']};
}}

/* 卡片样式 */
QFrame[frameShape="StyledPanel"],
QGroupBox {{
    background-color: {theme['card_background']};
    border: 1px solid {theme['border_color']};
    border-radius: 12px;
    padding: 16px;
}}

/* 按钮样式 */
QPushButton {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {theme['primary_color']},
                                stop:1 {theme['secondary_color']});
    color: white;
    border: none;
    border-radius: 8px;
    padding: 10px 20px;
    font-weight: bold;
    min-height: 36px;
}}

QPushButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {theme['secondary_color']},
                                stop:1 {theme['primary_color']});
}}

QPushButton:pressed {{
    background: {theme['primary_color']};
}}

QPushButton:disabled {{
    background-color: #cccccc;
    color: #888888;
}}

/* 次要按钮 */
QPushButton[class="secondary"] {{
    background-color: {theme['card_background']};
    color: {theme['text_color']};
    border: 2px solid {theme['border_color']};
}}

QPushButton[class="secondary"]:hover {{
    background-color: {theme['border_color']};
}}

/* 输入框样式 */
QLineEdit, QTextEdit, QPlainTextEdit {{
    background-color: {theme['card_background']};
    border: 2px solid {theme['border_color']};
    border-radius: 8px;
    padding: 8px 12px;
    color: {theme['text_color']};
}}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border-color: {theme['primary_color']};
}}

/* 下拉框样式 */
QComboBox {{
    background-color: {theme['card_background']};
    border: 2px solid {theme['border_color']};
    border-radius: 8px;
    padding: 8px 12px;
    color: {theme['text_color']};
    min-height: 36px;
}}

QComboBox:hover {{
    border-color: {theme['primary_color']};
}}

QComboBox::drop-down {{
    border: none;
    width: 30px;
}}

QComboBox QAbstractItemView {{
    background-color: {theme['card_background']};
    border: 2px solid {theme['border_color']};
    border-radius: 8px;
    selection-background-color: {theme['primary_color']};
    selection-color: white;
}}

/* 标签页样式 */
QTabWidget::pane {{
    border: 1px solid {theme['border_color']};
    border-radius: 8px;
    background-color: {theme['card_background']};
}}

QTabBar::tab {{
    background-color: {theme['background']};
    color: {theme['text_color']};
    border: 1px solid {theme['border_color']};
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    padding: 10px 20px;
    margin-right: 4px;
}}

QTabBar::tab:selected {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {theme['primary_color']},
                                stop:1 {theme['secondary_color']});
    color: white;
}}

QTabBar::tab:hover:!selected {{
    background-color: {theme['border_color']};
}}

/* 滚动条样式 */
QScrollBar:vertical {{
    background-color: {theme['background']};
    width: 12px;
    border-radius: 6px;
}}

QScrollBar::handle:vertical {{
    background-color: {theme['border_color']};
    border-radius: 6px;
    min-height: 30px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {theme['primary_color']};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar:horizontal {{
    background-color: {theme['background']};
    height: 12px;
    border-radius: 6px;
}}

QScrollBar::handle:horizontal {{
    background-color: {theme['border_color']};
    border-radius: 6px;
    min-width: 30px;
}}

QScrollBar::handle:horizontal:hover {{
    background-color: {theme['primary_color']};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

/* 表格样式 */
QTableWidget, QTableView {{
    background-color: {theme['card_background']};
    border: 1px solid {theme['border_color']};
    border-radius: 8px;
    gridline-color: {theme['border_color']};
}}

QTableWidget::item, QTableView::item {{
    padding: 8px;
}}

QTableWidget::item:selected, QTableView::item:selected {{
    background-color: {theme['primary_color']};
    color: white;
}}

QHeaderView::section {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {theme['primary_color']},
                                stop:1 {theme['secondary_color']});
    color: white;
    padding: 10px;
    border: none;
    font-weight: bold;
}}

/* 进度条样式 */
QProgressBar {{
    background-color: {theme['border_color']};
    border: none;
    border-radius: 8px;
    text-align: center;
    height: 24px;
}}

QProgressBar::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {theme['primary_color']},
                                stop:1 {theme['secondary_color']});
    border-radius: 8px;
}}

/* 状态栏样式 */
QStatusBar {{
    background-color: {theme['card_background']};
    border-top: 1px solid {theme['border_color']};
    color: {theme['text_color']};
}}

/* 菜单样式 */
QMenuBar {{
    background-color: {theme['card_background']};
    border-bottom: 1px solid {theme['border_color']};
}}

QMenuBar::item {{
    padding: 8px 16px;
    background-color: transparent;
}}

QMenuBar::item:selected {{
    background-color: {theme['primary_color']};
    color: white;
}}

QMenu {{
    background-color: {theme['card_background']};
    border: 1px solid {theme['border_color']};
    border-radius: 8px;
}}

QMenu::item {{
    padding: 8px 24px;
}}

QMenu::item:selected {{
    background-color: {theme['primary_color']};
    color: white;
}}

/* 工具提示样式 */
QToolTip {{
    background-color: {theme['card_background']};
    color: {theme['text_color']};
    border: 1px solid {theme['border_color']};
    border-radius: 8px;
    padding: 8px;
}}
"""
        
        qss_path = os.path.join(self.theme_dir, "elegant_light.qss")
        try:
            with open(qss_path, 'w', encoding='utf-8') as f:
                f.write(qss_content)
            self.logger.debug(f"生成Elegant Light主题: {qss_path}")
        except Exception as e:
            self.logger.error(f"生成Elegant Light主题失败: {str(e)}")
    
    def _generate_dark_professional_theme(self) -> None:
        """生成Dark Professional主题QSS文件"""
        theme = self.BUILTIN_THEMES['dark_professional']
        qss_content = f"""
/* Dark Professional Theme - 专业深色主题 */

/* 全局样式 */
QWidget {{
    background-color: {theme['background']};
    color: {theme['text_color']};
    font-family: "Microsoft YaHei", "Segoe UI", Arial, sans-serif;
    font-size: 14px;
}}

/* 主窗口 */
QMainWindow {{
    background-color: {theme['background']};
}}

/* 卡片样式 */
QFrame[frameShape="StyledPanel"],
QGroupBox {{
    background-color: {theme['card_background']};
    border: 1px solid {theme['border_color']};
    border-radius: 12px;
    padding: 16px;
}}

/* 按钮样式 */
QPushButton {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {theme['primary_color']},
                                stop:1 {theme['secondary_color']});
    color: white;
    border: none;
    border-radius: 8px;
    padding: 10px 20px;
    font-weight: bold;
    min-height: 36px;
}}

QPushButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {theme['secondary_color']},
                                stop:1 {theme['primary_color']});
}}

QPushButton:pressed {{
    background: {theme['primary_color']};
}}

QPushButton:disabled {{
    background-color: #444444;
    color: #888888;
}}

/* 次要按钮 */
QPushButton[class="secondary"] {{
    background-color: {theme['card_background']};
    color: {theme['text_color']};
    border: 2px solid {theme['border_color']};
}}

QPushButton[class="secondary"]:hover {{
    background-color: {theme['border_color']};
}}

/* 输入框样式 */
QLineEdit, QTextEdit, QPlainTextEdit {{
    background-color: {theme['card_background']};
    border: 2px solid {theme['border_color']};
    border-radius: 8px;
    padding: 8px 12px;
    color: {theme['text_color']};
}}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border-color: {theme['primary_color']};
}}

/* 下拉框样式 */
QComboBox {{
    background-color: {theme['card_background']};
    border: 2px solid {theme['border_color']};
    border-radius: 8px;
    padding: 8px 12px;
    color: {theme['text_color']};
    min-height: 36px;
}}

QComboBox:hover {{
    border-color: {theme['primary_color']};
}}

QComboBox::drop-down {{
    border: none;
    width: 30px;
}}

QComboBox QAbstractItemView {{
    background-color: {theme['card_background']};
    border: 2px solid {theme['border_color']};
    border-radius: 8px;
    selection-background-color: {theme['primary_color']};
    selection-color: white;
}}

/* 标签页样式 */
QTabWidget::pane {{
    border: 1px solid {theme['border_color']};
    border-radius: 8px;
    background-color: {theme['card_background']};
}}

QTabBar::tab {{
    background-color: {theme['background']};
    color: {theme['text_color']};
    border: 1px solid {theme['border_color']};
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    padding: 10px 20px;
    margin-right: 4px;
}}

QTabBar::tab:selected {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {theme['primary_color']},
                                stop:1 {theme['secondary_color']});
    color: white;
}}

QTabBar::tab:hover:!selected {{
    background-color: {theme['border_color']};
}}

/* 滚动条样式 */
QScrollBar:vertical {{
    background-color: {theme['background']};
    width: 12px;
    border-radius: 6px;
}}

QScrollBar::handle:vertical {{
    background-color: {theme['border_color']};
    border-radius: 6px;
    min-height: 30px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {theme['primary_color']};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar:horizontal {{
    background-color: {theme['background']};
    height: 12px;
    border-radius: 6px;
}}

QScrollBar::handle:horizontal {{
    background-color: {theme['border_color']};
    border-radius: 6px;
    min-width: 30px;
}}

QScrollBar::handle:horizontal:hover {{
    background-color: {theme['primary_color']};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

/* 表格样式 */
QTableWidget, QTableView {{
    background-color: {theme['card_background']};
    border: 1px solid {theme['border_color']};
    border-radius: 8px;
    gridline-color: {theme['border_color']};
}}

QTableWidget::item, QTableView::item {{
    padding: 8px;
}}

QTableWidget::item:selected, QTableView::item:selected {{
    background-color: {theme['primary_color']};
    color: white;
}}

QHeaderView::section {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {theme['primary_color']},
                                stop:1 {theme['secondary_color']});
    color: white;
    padding: 10px;
    border: none;
    font-weight: bold;
}}

/* 进度条样式 */
QProgressBar {{
    background-color: {theme['border_color']};
    border: none;
    border-radius: 8px;
    text-align: center;
    height: 24px;
}}

QProgressBar::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 {theme['primary_color']},
                                stop:1 {theme['secondary_color']});
    border-radius: 8px;
}}

/* 状态栏样式 */
QStatusBar {{
    background-color: {theme['card_background']};
    border-top: 1px solid {theme['border_color']};
    color: {theme['text_color']};
}}

/* 菜单样式 */
QMenuBar {{
    background-color: {theme['card_background']};
    border-bottom: 1px solid {theme['border_color']};
}}

QMenuBar::item {{
    padding: 8px 16px;
    background-color: transparent;
}}

QMenuBar::item:selected {{
    background-color: {theme['primary_color']};
    color: white;
}}

QMenu {{
    background-color: {theme['card_background']};
    border: 1px solid {theme['border_color']};
    border-radius: 8px;
}}

QMenu::item {{
    padding: 8px 24px;
}}

QMenu::item:selected {{
    background-color: {theme['primary_color']};
    color: white;
}}

/* 工具提示样式 */
QToolTip {{
    background-color: {theme['card_background']};
    color: {theme['text_color']};
    border: 1px solid {theme['border_color']};
    border-radius: 8px;
    padding: 8px;
}}
"""
        
        qss_path = os.path.join(self.theme_dir, "dark_professional.qss")
        try:
            with open(qss_path, 'w', encoding='utf-8') as f:
                f.write(qss_content)
            self.logger.debug(f"生成Dark Professional主题: {qss_path}")
        except Exception as e:
            self.logger.error(f"生成Dark Professional主题失败: {str(e)}")
    
    def set_animation_enabled(self, enabled: bool) -> None:
        """设置是否启用主题切换动画
        
        Args:
            enabled: True启用动画，False禁用动画
        """
        self._animation_enabled = enabled
        self.logger.debug(f"主题切换动画: {'启用' if enabled else '禁用'}")
    
    def set_animation_duration(self, duration: int) -> None:
        """设置主题切换动画持续时间
        
        Args:
            duration: 动画持续时间（毫秒），建议200-300ms
        """
        self._animation_duration = max(100, min(1000, duration))
        self.logger.debug(f"主题切换动画持续时间: {self._animation_duration}ms")

    
    def get_theme_info(self, theme_name: str) -> Optional[Dict]:
        """获取主题信息
        
        Args:
            theme_name: 主题名称
            
        Returns:
            Optional[Dict]: 主题信息字典，不存在则返回None
        """
        if theme_name in self.BUILTIN_THEMES:
            return self.BUILTIN_THEMES[theme_name].copy()
        return None
    
    def get_builtin_themes(self) -> List[str]:
        """获取内置主题列表
        
        Returns:
            List[str]: 内置主题名称列表
        """
        return list(self.BUILTIN_THEMES.keys())
