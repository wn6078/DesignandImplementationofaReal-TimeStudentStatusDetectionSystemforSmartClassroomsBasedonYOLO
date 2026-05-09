"""
RecordDetailDialog - 记录详情对话框

显示历史记录的详细信息，包括时间、学生信息、行为类型、持续时间、置信度和截图。
"""

import logging
from typing import Optional, Dict, Any
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QFormLayout, QScrollArea, QWidget)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap, QFont

logger = logging.getLogger(__name__)


class RecordDetailDialog(QDialog):
    """记录详情对话框
    
    显示历史记录的完整详细信息。
    
    特性:
    - 显示完整的记录信息
    - 支持截图预览
    - 支持键盘ESC关闭
    - 支持主题切换
    """
    
    def __init__(self, record_data: Dict[str, Any], parent: Optional[QWidget] = None):
        """初始化详情对话框
        
        Args:
            record_data: 记录数据字典，包含以下字段：
                - time: 时间字符串
                - student_id: 学生ID
                - student_name: 学生姓名（可选）
                - behavior: 行为类型
                - duration: 持续时间
                - confidence: 置信度（可选）
                - screenshot_path: 截图路径（可选）
                - notes: 备注信息（可选）
            parent: 父组件
        """
        super().__init__(parent)
        
        self._record_data = record_data
        self._theme = "dark"  # 默认深色主题
        
        self._setup_ui()
        self._apply_styles()
        
        logger.info(f"RecordDetailDialog初始化完成: {record_data.get('student_id', 'Unknown')}")
    
    def _setup_ui(self):
        """设置UI"""
        # 设置对话框属性
        self.setWindowTitle("记录详情")
        self.setModal(True)
        self.setMinimumWidth(500)
        self.setMinimumHeight(400)
        
        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 24, 24, 24)
        main_layout.setSpacing(20)
        
        # 标题
        title_label = self._create_title()
        main_layout.addWidget(title_label)
        
        # 分隔线
        separator = self._create_separator()
        main_layout.addWidget(separator)
        
        # 滚动区域（用于长内容）
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QScrollArea.NoFrame)
        
        # 内容容器
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setSpacing(16)
        
        # 详细信息表单
        info_form = self._create_info_form()
        content_layout.addLayout(info_form)
        
        # 截图（如果有）
        if self._record_data.get('screenshot_path'):
            screenshot_widget = self._create_screenshot_widget()
            if screenshot_widget:
                content_layout.addWidget(screenshot_widget)
        
        # 备注（如果有）
        if self._record_data.get('notes'):
            notes_widget = self._create_notes_widget()
            content_layout.addWidget(notes_widget)
        
        content_layout.addStretch()
        
        scroll_area.setWidget(content_widget)
        main_layout.addWidget(scroll_area, 1)
        
        # 按钮栏
        button_layout = self._create_button_bar()
        main_layout.addLayout(button_layout)
    
    def _create_title(self) -> QLabel:
        """创建标题
        
        Returns:
            标题标签
        """
        student_id = self._record_data.get('student_id', '未知')
        student_name = self._record_data.get('student_name', '')
        
        if student_name:
            title_text = f"记录详情 - {student_id} ({student_name})"
        else:
            title_text = f"记录详情 - {student_id}"
        
        title_label = QLabel(title_text)
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        
        return title_label
    
    def _create_separator(self) -> QWidget:
        """创建分隔线
        
        Returns:
            分隔线组件
        """
        separator = QWidget()
        separator.setFixedHeight(1)
        separator.setObjectName("separator")
        return separator
    
    def _create_info_form(self) -> QFormLayout:
        """创建信息表单
        
        Returns:
            表单布局
        """
        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        form_layout.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        
        # 时间
        time_label = QLabel(self._record_data.get('time', '未知'))
        time_label.setObjectName("value_label")
        form_layout.addRow("时间:", time_label)
        
        # 学生ID
        student_id_label = QLabel(self._record_data.get('student_id', '未知'))
        student_id_label.setObjectName("value_label")
        form_layout.addRow("学生ID:", student_id_label)
        
        # 学生姓名（如果有）
        if self._record_data.get('student_name'):
            student_name_label = QLabel(self._record_data['student_name'])
            student_name_label.setObjectName("value_label")
            form_layout.addRow("学生姓名:", student_name_label)
        
        # 行为类型
        behavior_label = QLabel(self._record_data.get('behavior', '未知'))
        behavior_label.setObjectName("value_label")
        form_layout.addRow("行为类型:", behavior_label)
        
        # 持续时间
        duration_label = QLabel(self._record_data.get('duration', '未知'))
        duration_label.setObjectName("value_label")
        form_layout.addRow("持续时间:", duration_label)
        
        # 置信度（如果有）
        if 'confidence' in self._record_data:
            confidence = self._record_data['confidence']
            confidence_text = f"{confidence}%" if isinstance(confidence, (int, float)) else str(confidence)
            confidence_label = QLabel(confidence_text)
            confidence_label.setObjectName("value_label")
            form_layout.addRow("置信度:", confidence_label)
        
        return form_layout
    
    def _create_screenshot_widget(self) -> Optional[QWidget]:
        """创建截图组件
        
        Returns:
            截图组件，如果加载失败则返回None
        """
        screenshot_path = self._record_data.get('screenshot_path')
        if not screenshot_path:
            return None
        
        try:
            # 创建容器
            screenshot_container = QWidget()
            screenshot_layout = QVBoxLayout(screenshot_container)
            screenshot_layout.setSpacing(8)
            
            # 标题
            screenshot_title = QLabel("行为截图:")
            screenshot_title.setObjectName("section_title")
            screenshot_layout.addWidget(screenshot_title)
            
            # 图片
            screenshot_label = QLabel()
            screenshot_label.setAlignment(Qt.AlignCenter)
            screenshot_label.setObjectName("screenshot_label")
            
            pixmap = QPixmap(screenshot_path)
            if not pixmap.isNull():
                # 缩放图片以适应显示区域
                scaled_pixmap = pixmap.scaled(
                    450, 350, 
                    Qt.KeepAspectRatio, 
                    Qt.SmoothTransformation
                )
                screenshot_label.setPixmap(scaled_pixmap)
            else:
                screenshot_label.setText("无法加载截图")
                logger.warning(f"无法加载截图: {screenshot_path}")
            
            screenshot_layout.addWidget(screenshot_label)
            
            return screenshot_container
            
        except Exception as e:
            logger.error(f"创建截图组件失败: {str(e)}")
            return None
    
    def _create_notes_widget(self) -> QWidget:
        """创建备注组件
        
        Returns:
            备注组件
        """
        notes_container = QWidget()
        notes_layout = QVBoxLayout(notes_container)
        notes_layout.setSpacing(8)
        
        # 标题
        notes_title = QLabel("备注:")
        notes_title.setObjectName("section_title")
        notes_layout.addWidget(notes_title)
        
        # 备注内容
        notes_content = QLabel(self._record_data.get('notes', ''))
        notes_content.setWordWrap(True)
        notes_content.setObjectName("notes_content")
        notes_layout.addWidget(notes_content)
        
        return notes_container
    
    def _create_button_bar(self) -> QHBoxLayout:
        """创建按钮栏
        
        Returns:
            按钮栏布局
        """
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        # 关闭按钮
        close_button = QPushButton("关闭")
        close_button.setFixedHeight(36)
        close_button.setMinimumWidth(100)
        close_button.setObjectName("close_button")
        close_button.clicked.connect(self.close)
        close_button.setDefault(True)
        
        button_layout.addWidget(close_button)
        
        return button_layout
    
    def _apply_styles(self):
        """应用样式"""
        if self._theme == "dark":
            self._apply_dark_theme()
        else:
            self._apply_light_theme()
    
    def _apply_dark_theme(self):
        """应用深色主题"""
        self.setStyleSheet("""
            QDialog {
                background-color: #1c1c1e;
                color: #f5f5f7;
            }
            
            QLabel {
                color: #f5f5f7;
                font-size: 14px;
            }
            
            QLabel#value_label {
                color: #e5e5e7;
                font-size: 14px;
            }
            
            QLabel#section_title {
                color: #f5f5f7;
                font-size: 15px;
                font-weight: bold;
            }
            
            QLabel#notes_content {
                color: #d1d1d6;
                font-size: 13px;
                padding: 12px;
                background-color: #2d2d2f;
                border-radius: 8px;
            }
            
            QLabel#screenshot_label {
                background-color: #2d2d2f;
                border-radius: 8px;
                padding: 8px;
            }
            
            QWidget#separator {
                background-color: #48484a;
            }
            
            QPushButton#close_button {
                background-color: #6366f1;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                font-size: 14px;
                font-weight: bold;
                padding: 8px 16px;
            }
            
            QPushButton#close_button:hover {
                background-color: #8b5cf6;
            }
            
            QPushButton#close_button:pressed {
                background-color: #5b21b6;
            }
            
            QScrollArea {
                background-color: transparent;
                border: none;
            }
            
            QScrollBar:vertical {
                background-color: #2d2d2f;
                width: 10px;
                border-radius: 5px;
            }
            
            QScrollBar::handle:vertical {
                background-color: #48484a;
                border-radius: 5px;
                min-height: 20px;
            }
            
            QScrollBar::handle:vertical:hover {
                background-color: #6366f1;
            }
            
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)
    
    def _apply_light_theme(self):
        """应用浅色主题"""
        self.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
                color: #1d1d1f;
            }
            
            QLabel {
                color: #1d1d1f;
                font-size: 14px;
            }
            
            QLabel#value_label {
                color: #3a3a3c;
                font-size: 14px;
            }
            
            QLabel#section_title {
                color: #1d1d1f;
                font-size: 15px;
                font-weight: bold;
            }
            
            QLabel#notes_content {
                color: #3a3a3c;
                font-size: 13px;
                padding: 12px;
                background-color: #f5f5f7;
                border-radius: 8px;
            }
            
            QLabel#screenshot_label {
                background-color: #f5f5f7;
                border-radius: 8px;
                padding: 8px;
            }
            
            QWidget#separator {
                background-color: #d1d1d6;
            }
            
            QPushButton#close_button {
                background-color: #6366f1;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                font-size: 14px;
                font-weight: bold;
                padding: 8px 16px;
            }
            
            QPushButton#close_button:hover {
                background-color: #8b5cf6;
            }
            
            QPushButton#close_button:pressed {
                background-color: #5b21b6;
            }
            
            QScrollArea {
                background-color: transparent;
                border: none;
            }
            
            QScrollBar:vertical {
                background-color: #f5f5f7;
                width: 10px;
                border-radius: 5px;
            }
            
            QScrollBar::handle:vertical {
                background-color: #d1d1d6;
                border-radius: 5px;
                min-height: 20px;
            }
            
            QScrollBar::handle:vertical:hover {
                background-color: #6366f1;
            }
            
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)
    
    def set_theme(self, theme: str):
        """设置主题
        
        Args:
            theme: 主题名称 ("dark" 或 "light")
        """
        self._theme = theme
        self._apply_styles()
        logger.info(f"RecordDetailDialog主题已切换: {theme}")
    
    def keyPressEvent(self, event):
        """键盘事件处理
        
        Args:
            event: 键盘事件
        """
        if event.key() == Qt.Key_Escape:
            self.close()
            logger.debug("通过ESC键关闭对话框")
        else:
            super().keyPressEvent(event)
