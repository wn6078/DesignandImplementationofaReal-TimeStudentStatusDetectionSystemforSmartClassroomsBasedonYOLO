"""
StudentSelector组件 - 学生ID筛选器

提供下拉选择框，支持学生ID列表显示和搜索/过滤功能
用于选择特定学生查看其行为变化轨迹
"""

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QComboBox, QLineEdit, QPushButton, QFrame)
from PyQt5.QtCore import Qt, pyqtSignal, QSortFilterProxyModel
from PyQt5.QtGui import QStandardItemModel, QStandardItem
from typing import List, Optional


class StudentSelector(QWidget):
    """学生ID筛选器组件
    
    提供学生选择功能，支持：
    - 下拉选择框显示学生ID列表
    - 搜索/过滤功能
    - 清除选择功能
    
    Signals:
        student_selected: 学生选择信号，参数为学生ID（int）
        selection_cleared: 清除选择信号
    """
    
    # 信号定义
    student_selected = pyqtSignal(int)
    selection_cleared = pyqtSignal()
    
    def __init__(self, parent=None):
        """初始化学生选择器
        
        Args:
            parent: 父组件
        """
        super().__init__(parent)
        self.student_list: List[int] = []
        self.current_student: Optional[int] = None
        
        self._init_ui()
    
    def _init_ui(self):
        """初始化界面"""
        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(10)
        
        # 容器框架
        container = QFrame()
        container.setObjectName("studentSelectorContainer")
        container.setStyleSheet("""
            QFrame#studentSelectorContainer {
                background-color: #f8f9fa;
                border-radius: 8px;
                padding: 15px;
            }
        """)
        
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(15, 15, 15, 15)
        container_layout.setSpacing(10)
        
        # 标签
        label = QLabel("选择学生ID：")
        label.setStyleSheet("""
            font-size: 13px;
            font-weight: 500;
            color: #333333;
        """)
        container_layout.addWidget(label)
        
        # 选择器行
        selector_layout = QHBoxLayout()
        selector_layout.setSpacing(10)
        
        # 搜索框
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("搜索学生ID...")
        self.search_box.setStyleSheet("""
            QLineEdit {
                padding: 8px 12px;
                border: 1px solid #d0d0d0;
                border-radius: 6px;
                font-size: 13px;
                background-color: #ffffff;
            }
            QLineEdit:focus {
                border: 1px solid #667eea;
            }
        """)
        self.search_box.textChanged.connect(self._on_search_text_changed)
        selector_layout.addWidget(self.search_box, 1)
        
        # 下拉选择框
        self.combo_box = QComboBox()
        self.combo_box.setStyleSheet("""
            QComboBox {
                padding: 8px 12px;
                border: 1px solid #d0d0d0;
                border-radius: 6px;
                font-size: 13px;
                background-color: #ffffff;
                min-width: 150px;
            }
            QComboBox:hover {
                border: 1px solid #667eea;
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #666666;
                margin-right: 10px;
            }
            QComboBox QAbstractItemView {
                border: 1px solid #d0d0d0;
                border-radius: 6px;
                background-color: #ffffff;
                selection-background-color: #667eea;
                selection-color: #ffffff;
                padding: 5px;
            }
        """)
        self.combo_box.currentIndexChanged.connect(self._on_selection_changed)
        selector_layout.addWidget(self.combo_box, 2)
        
        # 清除按钮
        self.clear_button = QPushButton("清除")
        self.clear_button.setStyleSheet("""
            QPushButton {
                padding: 8px 16px;
                border: 1px solid #d0d0d0;
                border-radius: 6px;
                font-size: 13px;
                background-color: #ffffff;
                color: #666666;
            }
            QPushButton:hover {
                background-color: #f0f0f0;
                border: 1px solid #999999;
            }
            QPushButton:pressed {
                background-color: #e0e0e0;
            }
            QPushButton:disabled {
                background-color: #f5f5f5;
                color: #cccccc;
                border: 1px solid #e0e0e0;
            }
        """)
        self.clear_button.clicked.connect(self.clear_selection)
        self.clear_button.setEnabled(False)
        selector_layout.addWidget(self.clear_button)
        
        container_layout.addLayout(selector_layout)
        
        # 提示信息
        self.info_label = QLabel("请先选择学生以查看其行为变化轨迹")
        self.info_label.setStyleSheet("""
            font-size: 12px;
            color: #888888;
            padding: 5px;
        """)
        self.info_label.setAlignment(Qt.AlignCenter)
        container_layout.addWidget(self.info_label)
        
        main_layout.addWidget(container)
        
        # 初始化数据模型
        self._init_data_model()
    
    def _init_data_model(self):
        """初始化数据模型"""
        # 创建数据模型
        self.model = QStandardItemModel()
        
        # 创建过滤代理模型
        self.proxy_model = QSortFilterProxyModel()
        self.proxy_model.setSourceModel(self.model)
        self.proxy_model.setFilterCaseSensitivity(Qt.CaseInsensitive)
        
        # 设置到ComboBox
        self.combo_box.setModel(self.proxy_model)
        
        # 添加默认项
        self._add_placeholder_item()
    
    def _add_placeholder_item(self):
        """添加占位符项"""
        self.model.clear()
        item = QStandardItem("请选择学生")
        item.setData(None, Qt.UserRole)  # 存储None表示未选择
        item.setEnabled(False)  # 禁用占位符项
        self.model.appendRow(item)
        self.combo_box.setCurrentIndex(0)
    
    def set_student_list(self, students: List[int]):
        """设置学生ID列表
        
        Args:
            students: 学生ID列表
        """
        self.student_list = sorted(students)  # 排序
        self._update_combo_box()
    
    def _update_combo_box(self):
        """更新下拉选择框"""
        # 保存当前选择
        current_student = self.current_student
        
        # 清空模型
        self.model.clear()
        
        # 添加占位符
        placeholder = QStandardItem("请选择学生")
        placeholder.setData(None, Qt.UserRole)
        placeholder.setEnabled(False)
        self.model.appendRow(placeholder)
        
        # 添加学生ID
        for student_id in self.student_list:
            item = QStandardItem(f"学生 {student_id}")
            item.setData(student_id, Qt.UserRole)
            self.model.appendRow(item)
        
        # 恢复选择
        if current_student is not None and current_student in self.student_list:
            self._select_student_by_id(current_student)
        else:
            self.combo_box.setCurrentIndex(0)
    
    def _select_student_by_id(self, student_id: int):
        """根据学生ID选择项
        
        Args:
            student_id: 学生ID
        """
        for i in range(self.model.rowCount()):
            item = self.model.item(i)
            if item.data(Qt.UserRole) == student_id:
                # 在代理模型中查找对应的索引
                source_index = self.model.indexFromItem(item)
                proxy_index = self.proxy_model.mapFromSource(source_index)
                self.combo_box.setCurrentIndex(proxy_index.row())
                break
    
    def _on_search_text_changed(self, text: str):
        """搜索文本改变事件
        
        Args:
            text: 搜索文本
        """
        # 设置过滤器
        self.proxy_model.setFilterFixedString(text)
        
        # 如果有搜索结果，自动选择第一个（跳过占位符）
        if text and self.proxy_model.rowCount() > 1:
            self.combo_box.setCurrentIndex(1)
    
    def _on_selection_changed(self, index: int):
        """选择改变事件
        
        Args:
            index: 选择的索引
        """
        if index < 0:
            return
        
        # 获取选择的学生ID
        proxy_index = self.proxy_model.index(index, 0)
        source_index = self.proxy_model.mapToSource(proxy_index)
        item = self.model.itemFromIndex(source_index)
        
        if item:
            student_id = item.data(Qt.UserRole)
            
            if student_id is not None:
                # 有效选择
                self.current_student = student_id
                self.clear_button.setEnabled(True)
                self.info_label.setText(f"已选择学生 {student_id}")
                self.student_selected.emit(student_id)
            else:
                # 占位符项
                self.current_student = None
                self.clear_button.setEnabled(False)
                self.info_label.setText("请先选择学生以查看其行为变化轨迹")
    
    def get_selected_student(self) -> Optional[int]:
        """获取当前选择的学生ID
        
        Returns:
            学生ID，未选择则返回None
        """
        return self.current_student
    
    def clear_selection(self):
        """清除选择"""
        self.current_student = None
        self.search_box.clear()
        self.combo_box.setCurrentIndex(0)
        self.clear_button.setEnabled(False)
        self.info_label.setText("请先选择学生以查看其行为变化轨迹")
        self.selection_cleared.emit()
    
    def set_enabled(self, enabled: bool):
        """设置组件启用状态
        
        Args:
            enabled: 是否启用
        """
        self.search_box.setEnabled(enabled)
        self.combo_box.setEnabled(enabled)
        if not enabled:
            self.clear_button.setEnabled(False)
