"""
HistoryPage - 历史记录页

显示历史记录表格和筛选功能。
"""

import logging
import csv
import json
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QLineEdit, QTableWidget, QDateEdit,
                             QTableWidgetItem, QHeaderView, QFrame, QFileDialog,
                             QMessageBox)
from PyQt5.QtCore import Qt, pyqtSignal, QDate
from PyQt5.QtGui import QFont

from gui.components.page_base import PageBase
from gui.utils.pagination_manager import PaginationManager
from gui.components.record_detail_dialog import RecordDetailDialog

logger = logging.getLogger(__name__)


class HistoryPage(PageBase):
    """历史记录页
    
    显示历史记录表格，支持时间筛选和搜索功能。
    简化设计，专注核心功能。
    """
    
    record_selected = pyqtSignal(int)
    filter_applied = pyqtSignal(QDate, QDate, str)
    page_changed = pyqtSignal(int)  # 页面切换信号，参数为新页码
    filter_requested = pyqtSignal(str, str)  # (start_date, end_date) ISO格式字符串
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        
        # 分页管理器
        self._pagination_manager = PaginationManager(page_size=20)
        
        # 存储记录数据（用于详情显示）
        self._records_data: List[Dict[str, Any]] = []
        
        self._setup_ui()
        logger.info("HistoryPage初始化完成")
    
    def _setup_ui(self):
        """设置UI"""
        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(24, 24, 24, 24)
        self._main_layout.setSpacing(16)
        
        # 筛选工具栏
        toolbar = self._create_toolbar()
        self._main_layout.addLayout(toolbar)
        
        # 表格
        self._table = self._create_table()
        self._main_layout.addWidget(self._table, 1)
        
        # 底部信息栏
        info_bar = self._create_info_bar()
        self._main_layout.addLayout(info_bar)
    
    def _create_toolbar(self) -> QHBoxLayout:
        """创建工具栏
        
        Returns:
            工具栏布局
        """
        toolbar = QHBoxLayout()
        toolbar.setSpacing(12)
        
        # 时间范围筛选
        time_label = QLabel("📅 时间范围:")
        time_label.setStyleSheet("color: #f5f5f7; font-size: 14px; font-weight: bold;")
        toolbar.addWidget(time_label)
        
        self._date_start = QDateEdit()
        self._date_start.setCalendarPopup(True)
        self._date_start.setDate(QDate.currentDate().addDays(-7))
        self._date_start.setStyleSheet(self._get_date_style())
        toolbar.addWidget(self._date_start)
        
        separator = QLabel("-")
        separator.setStyleSheet("color: #a1a1a6; font-size: 14px;")
        toolbar.addWidget(separator)
        
        self._date_end = QDateEdit()
        self._date_end.setCalendarPopup(True)
        self._date_end.setDate(QDate.currentDate())
        self._date_end.setStyleSheet(self._get_date_style())
        toolbar.addWidget(self._date_end)
        
        # 搜索框
        self._search_box = QLineEdit()
        self._search_box.setPlaceholderText("🔍 搜索学生ID或行为类型...")
        self._search_box.setMinimumWidth(200)
        self._search_box.setStyleSheet("""
            QLineEdit {
                background-color: #2d2d2f;
                color: #f5f5f7;
                border: 1px solid #48484a;
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 14px;
            }
            QLineEdit:focus {
                border-color: #6366f1;
            }
        """)
        toolbar.addWidget(self._search_box)
        
        # 筛选按钮
        self._filter_button = QPushButton("🔍 筛选")
        self._filter_button.setFixedHeight(36)
        self._filter_button.setMinimumWidth(100)
        self._filter_button.setStyleSheet("""
            QPushButton {
                background-color: #6366f1;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #8b5cf6;
            }
            QPushButton:pressed {
                background-color: #5b21b6;
            }
        """)
        self._filter_button.clicked.connect(self._on_filter_clicked)
        toolbar.addWidget(self._filter_button)
        
        # 导出按钮
        self._export_button = QPushButton("📥 导出")
        self._export_button.setFixedHeight(36)
        self._export_button.setMinimumWidth(100)
        self._export_button.setStyleSheet("""
            QPushButton {
                background-color: #10b981;
                color: #ffffff;
                border: none;
                border-radius: 8px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #059669;
            }
            QPushButton:pressed {
                background-color: #047857;
            }
        """)
        self._export_button.clicked.connect(self._on_export_clicked)
        toolbar.addWidget(self._export_button)
        
        toolbar.addStretch()
        
        return toolbar
    
    def _create_table(self) -> QTableWidget:
        """创建表格
        
        Returns:
            表格组件
        """
        table = QTableWidget(0, 5)
        table.setHorizontalHeaderLabels(["时间", "学生ID", "行为类型", "持续时间", "详情"])
        
        # 设置表格样式
        table.setStyleSheet("""
            QTableWidget {
                background-color: #2d2d2f;
                color: #f5f5f7;
                border-radius: 16px;
                gridline-color: #48484a;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #48484a;
            }
            QTableWidget::item:selected {
                background-color: #6366f1;
            }
            QHeaderView::section {
                background-color: #1c1c1e;
                color: #f5f5f7;
                padding: 12px;
                border: none;
                font-weight: bold;
                font-size: 14px;
            }
        """)
        
        # 设置列宽
        header = table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # 时间
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # 学生ID
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # 行为类型
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # 持续时间
        header.setSectionResizeMode(4, QHeaderView.Stretch)  # 详情
        
        # 设置行高
        table.verticalHeader().setDefaultSectionSize(40)
        table.verticalHeader().setVisible(False)
        
        # 连接行选择信号
        table.itemSelectionChanged.connect(self._on_row_selected)
        
        logger.debug("表格创建完成")
        return table
        table.setStyleSheet("""
            QTableWidget {
                background-color: #2d2d2f;
                color: #f5f5f7;
                border-radius: 16px;
                gridline-color: #48484a;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #48484a;
            }
            QTableWidget::item:selected {
                background-color: #6366f1;
            }
            QHeaderView::section {
                background-color: #1c1c1e;
                color: #f5f5f7;
                padding: 12px;
                border: none;
                font-weight: bold;
                font-size: 14px;
            }
        """)
        
        # 设置列宽
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # 时间
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # 学生ID
        header.setSectionResizeMode(2, QHeaderView.Stretch)           # 行为类型
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # 持续时间
        header.setSectionResizeMode(4, QHeaderView.Fixed)             # 详情
        table.setColumnWidth(4, 80)
        
        # 设置行为
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setSelectionMode(QTableWidget.SingleSelection)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        
        # 连接信号
        table.itemSelectionChanged.connect(self._on_row_selected)
        
        return table
    
    def _create_info_bar(self) -> QHBoxLayout:
        """创建信息栏
        
        Returns:
            信息栏布局
        """
        info_bar = QHBoxLayout()
        info_bar.setSpacing(12)
        
        # 记录统计
        self._record_count_label = QLabel("📊 共 0 条记录 | 暂无数据")
        self._record_count_label.setStyleSheet("color: #6366f1; font-size: 13px; font-weight: bold;")
        info_bar.addWidget(self._record_count_label)
        
        info_bar.addStretch()
        
        # 上一页按钮
        self._prev_button = QPushButton("◀ 上一页")
        self._prev_button.setFixedHeight(32)
        self._prev_button.setMinimumWidth(90)
        self._prev_button.setStyleSheet("""
            QPushButton {
                background-color: #3a3a3c;
                color: #f5f5f7;
                border: none;
                border-radius: 6px;
                font-size: 13px;
                padding: 0 12px;
            }
            QPushButton:hover:!disabled {
                background-color: #48484a;
            }
            QPushButton:pressed:!disabled {
                background-color: #5a5a5c;
            }
            QPushButton:disabled {
                background-color: #2d2d2f;
                color: #636366;
            }
        """)
        self._prev_button.clicked.connect(self._on_prev_page)
        info_bar.addWidget(self._prev_button)
        
        # 页码信息
        self._page_label = QLabel(f"📄 第 1 页 / 共 1 页")
        self._page_label.setStyleSheet("color: #f5f5f7; font-size: 13px; margin: 0 8px; font-weight: bold;")
        info_bar.addWidget(self._page_label)
        
        # 下一页按钮
        self._next_button = QPushButton("下一页 ▶")
        self._next_button.setFixedHeight(32)
        self._next_button.setMinimumWidth(90)
        self._next_button.setStyleSheet("""
            QPushButton {
                background-color: #3a3a3c;
                color: #f5f5f7;
                border: none;
                border-radius: 6px;
                font-size: 13px;
                padding: 0 12px;
            }
            QPushButton:hover:!disabled {
                background-color: #48484a;
            }
            QPushButton:pressed:!disabled {
                background-color: #5a5a5c;
            }
            QPushButton:disabled {
                background-color: #2d2d2f;
                color: #636366;
            }
        """)
        self._next_button.clicked.connect(self._on_next_page)
        info_bar.addWidget(self._next_button)
        
        # 初始化按钮状态
        self._update_button_states()
        
        return info_bar
    
    def _get_date_style(self) -> str:
        """获取日期选择器样式
        
        Returns:
            样式字符串
        """
        return """
            QDateEdit {
                background-color: #2d2d2f;
                color: #f5f5f7;
                border: 1px solid #48484a;
                border-radius: 8px;
                padding: 6px 10px;
                font-size: 14px;
            }
            QDateEdit:hover {
                border-color: #6366f1;
            }
            QDateEdit::drop-down {
                border: none;
                width: 20px;
            }
        """
    
    def _on_filter_clicked(self):
        """筛选按钮点击事件"""
        start_date = self._date_start.date()
        end_date = self._date_end.date()
        search_text = self._search_box.text().strip()
        
        self.filter_applied.emit(start_date, end_date, search_text)
        
        # 发射 filter_requested 信号，传递 ISO 格式日期字符串
        start_str = start_date.toString("yyyy-MM-dd")
        end_str = end_date.toString("yyyy-MM-dd")
        self.filter_requested.emit(start_str, end_str)
        
        # 本地搜索过滤
        if search_text:
            match_count = self._apply_local_search(search_text)
            if match_count == 0:
                logger.warning(f"⚠️ 搜索无结果: 未找到包含 '{search_text}' 的记录")
            else:
                logger.info(f"✨ 搜索成功: 找到 {match_count} 条匹配记录")
        else:
            for row in range(self._table.rowCount()):
                self._table.setRowHidden(row, False)
            logger.info(f"📋 已显示全部 {self._table.rowCount()} 条记录")
        
        logger.info(f"🔎 筛选条件 - 日期: {start_str} 至 {end_str}, 搜索词: {search_text if search_text else '无'}")
    
    def _apply_local_search(self, search_text: str):
        """本地搜索过滤
        
        Args:
            search_text: 搜索文本
        """
        search_lower = search_text.lower()
        match_count = 0
        total_count = self._table.rowCount()
        
        for row in range(total_count):
            student_id_item = self._table.item(row, 1)
            behavior_item = self._table.item(row, 2)
            
            if student_id_item and behavior_item:
                student_id = student_id_item.text().lower()
                behavior = behavior_item.text().lower()
                
                match = search_lower in student_id or search_lower in behavior
                self._table.setRowHidden(row, not match)
                if match:
                    match_count += 1
        
        # 返回搜索结果统计
        logger.info(f"🔍 搜索完成: 在 {total_count} 条记录中找到 {match_count} 条匹配")
        return match_count
    
    def _on_row_selected(self):
        """行选择事件"""
        selected_rows = self._table.selectedItems()
        if selected_rows:
            row = selected_rows[0].row()
            self.record_selected.emit(row)
            logger.debug(f"选择记录: 行 {row}")
    
    def _on_prev_page(self):
        """上一页按钮点击事件"""
        if self._pagination_manager.prev_page():
            current_page = self._pagination_manager.get_current_page()
            logger.info(f"切换到上一页: 第{current_page}页")
            self._update_pagination_ui()
            self.page_changed.emit(current_page)
    
    def _on_next_page(self):
        """下一页按钮点击事件"""
        if self._pagination_manager.next_page():
            current_page = self._pagination_manager.get_current_page()
            logger.info(f"切换到下一页: 第{current_page}页")
            self._update_pagination_ui()
            self.page_changed.emit(current_page)
    
    def _update_button_states(self):
        """更新按钮状态（第一页/最后一页禁用）"""
        self._prev_button.setEnabled(not self._pagination_manager.is_first_page())
        self._next_button.setEnabled(not self._pagination_manager.is_last_page())
    
    def _update_pagination_ui(self):
        """更新分页UI显示"""
        current_page = self._pagination_manager.get_current_page()
        total_pages = self._pagination_manager.get_total_pages()
        total_records = self._pagination_manager.get_total_records()
        
        self._page_label.setText(f"📄 第 {current_page} 页 / 共 {total_pages} 页 | 📊 共 {total_records} 条")
        self._record_count_label.setText(f"📊 共 {total_records} 条记录 | ✅ 已加载")
        self._update_button_states()
    
    def load_page(self, page: int = None):
        """加载指定页的数据
        
        此方法应该由外部调用，传入数据加载逻辑。
        这里只负责UI更新，实际数据加载由调用者完成。
        
        Args:
            page: 页码（从1开始），如果为None则加载当前页
            
        Returns:
            (start, end): 需要加载的记录范围
        """
        if page is not None:
            if not self._pagination_manager.goto_page(page):
                logger.warning(f"无法跳转到页面: {page}")
                return None
        
        # 获取当前页的记录范围
        start, end = self._pagination_manager.get_page_range()
        
        # 更新UI
        self._update_pagination_ui()
        
        logger.info(f"加载第{self._pagination_manager.get_current_page()}页数据: 记录范围[{start}, {end})")
        
        return start, end
    
    def add_record(self, time: str, student_id: str, behavior: str, duration: str, 
                   record_data: Optional[Dict[str, Any]] = None):
        """添加记录
        
        Args:
            time: 时间
            student_id: 学生ID
            behavior: 行为类型
            duration: 持续时间
            record_data: 完整的记录数据（用于详情显示）
        """
        row = self._table.rowCount()
        self._table.insertRow(row)
        
        self._table.setItem(row, 0, QTableWidgetItem(time))
        self._table.setItem(row, 1, QTableWidgetItem(student_id))
        self._table.setItem(row, 2, QTableWidgetItem(behavior))
        self._table.setItem(row, 3, QTableWidgetItem(duration))
        
        # 存储完整记录数据
        if record_data is None:
            record_data = {
                'time': time,
                'student_id': student_id,
                'behavior': behavior,
                'duration': duration
            }
        self._records_data.append(record_data)
        
        # 详情按钮
        detail_btn = QPushButton("查看")
        detail_btn.setStyleSheet("""
            QPushButton {
                background-color: #6366f1;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 4px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #8b5cf6;
            }
        """)
        detail_btn.clicked.connect(lambda: self.show_record_detail(row))
        self._table.setCellWidget(row, 4, detail_btn)
        
        # 更明显的日志提示
        logger.debug(f"✓ 添加记录 [{row+1}]: 学生 {student_id} - 行为 {behavior} ({duration})")
    
    def clear_records(self):
        """清空记录"""
        old_count = self._table.rowCount()
        self._table.setRowCount(0)
        self._records_data.clear()
        self._update_record_count()
        logger.info(f"🗑️ 已清空 {old_count} 条旧记录，表格已重置")
        logger.debug("清空记录")
    
    def show_record_detail(self, row: int):
        """显示记录详情
        
        Args:
            row: 记录行号
        """
        if 0 <= row < len(self._records_data):
            record_data = self._records_data[row]
            
            # 创建并显示详情对话框
            dialog = RecordDetailDialog(record_data, self)
            dialog.exec_()
            
            logger.info(f"显示记录详情: 行{row}, 学生ID={record_data.get('student_id', 'Unknown')}")
        else:
            logger.warning(f"无效的记录行号: {row}, 总记录数: {len(self._records_data)}")
    
    def update_pagination(self, current_page: int, total_pages: int, total_records: int):
        """更新分页信息
        
        Args:
            current_page: 当前页码
            total_pages: 总页数
            total_records: 总记录数
        """
        # 使用PaginationManager管理分页状态
        self._pagination_manager.set_total_records(total_records)
        if current_page != self._pagination_manager.get_current_page():
            self._pagination_manager.goto_page(current_page)
        
        # 更新UI
        self._update_pagination_ui()
        
        logger.debug(f"更新分页: 第{current_page}页/共{total_pages}页, 共{total_records}条记录")
    
    def _update_record_count(self):
        """更新记录数"""
        count = self._table.rowCount()
        if count == 0:
            self._record_count_label.setText(f"📊 共 {count} 条记录 | ⚠️ 表格为空 - 请加载数据或调整筛选条件")
            logger.info("📭 表格为空 - 暂无行为记录数据")
        else:
            self._record_count_label.setText(f"📊 共 {count} 条记录 | ✅ 数据已加载 | 💡 点击行可查看详情")
            logger.info(f"📈 表格已更新 - 当前显示 {count} 条行为记录")
    
    def get_pagination_manager(self) -> PaginationManager:
        """获取分页管理器
        
        Returns:
            分页管理器实例
        """
        return self._pagination_manager
    
    def apply_layout_mode(self, mode: str):
        """应用布局模式
        
        Args:
            mode: 布局模式 ("wide", "standard", "compact")
        """
        super().apply_layout_mode(mode)
        
        # 历史记录页布局相对固定，主要调整间距
        if mode == "compact":
            self._main_layout.setContentsMargins(16, 16, 16, 16)
            self._main_layout.setSpacing(12)
        else:
            self._main_layout.setContentsMargins(24, 24, 24, 24)
            self._main_layout.setSpacing(16)
        
        logger.info(f"HistoryPage布局模式已应用: {mode}")

    def on_page_activated(self):
        """页面激活时调用

        当页面被切换到前台时调用。
        """
        super().on_page_activated()
        logger.info("HistoryPage 已激活")
        # 可以在这里启动定时器或刷新数据

    def on_page_deactivated(self):
        """页面停用时调用

        当页面被切换到后台时调用。
        """
        super().on_page_deactivated()
        logger.info("HistoryPage 已停用")
        # 可以在这里停止定时器或清理资源

    def on_theme_changed(self, theme_name: str):
        """主题改变时调用
        
        Args:
            theme_name: 主题名称 ("dark", "light")
        """
        super().on_theme_changed(theme_name)
        logger.info(f"HistoryPage 主题已切换: {theme_name}")
        
        if theme_name == 'dark':
            self._apply_dark_theme()
        else:
            self._apply_light_theme()

    def _apply_dark_theme(self):
        """应用深色主题"""
        # 表格样式
        self._table.setStyleSheet("""
            QTableWidget {
                background-color: #2d2d2f;
                color: #f5f5f7;
                border-radius: 16px;
                gridline-color: #48484a;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #48484a;
            }
            QTableWidget::item:selected {
                background-color: #6366f1;
            }
            QHeaderView::section {
                background-color: #1c1c1e;
                color: #f5f5f7;
                padding: 12px;
                border: none;
                font-weight: bold;
                font-size: 14px;
            }
        """)
        
        # 按钮样式
        button_style = """
            QPushButton {
                background-color: #3a3a3c;
                color: #f5f5f7;
                border: none;
                border-radius: 6px;
                padding: 0 12px;
            }
            QPushButton:hover:!disabled {
                background-color: #48484a;
            }
        """
        self._filter_button.setStyleSheet(button_style)
        self._prev_button.setStyleSheet(button_style)
        self._next_button.setStyleSheet(button_style)
        
        # 搜索框样式
        search_box_style = """
            QLineEdit {
                background-color: #2d2d2f;
                color: #f5f5f7;
                border: 1px solid #48484a;
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 14px;
            }
            QLineEdit:focus {
                border-color: #6366f1;
            }
        """
        self._search_box.setStyleSheet(search_box_style)

    def _apply_light_theme(self):
        """应用浅色主题"""
        # 表格样式
        self._table.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                color: #1c1c1e;
                border-radius: 16px;
                gridline-color: #e5e5e7;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #e5e5e7;
            }
            QTableWidget::item:selected {
                background-color: #6366f1;
            }
            QHeaderView::section {
                background-color: #f5f5f7;
                color: #1c1c1e;
                padding: 12px;
                border: none;
                font-weight: bold;
                font-size: 14px;
            }
        """)
        
        # 按钮样式
        button_style = """
            QPushButton {
                background-color: #e5e5e7;
                color: #1c1c1e;
                border: none;
                border-radius: 6px;
                padding: 0 12px;
            }
            QPushButton:hover:!disabled {
                background-color: #d1d1d6;
            }
        """
        self._filter_button.setStyleSheet(button_style)
        self._prev_button.setStyleSheet(button_style)
        self._next_button.setStyleSheet(button_style)
        
        # 搜索框样式
        search_box_style = """
            QLineEdit {
                background-color: #ffffff;
                color: #1c1c1e;
                border: 1px solid #e5e5e7;
                border-radius: 8px;
                padding: 8px 12px;
                font-size: 14px;
            }
            QLineEdit:focus {
                border-color: #6366f1;
            }
        """
        self._search_box.setStyleSheet(search_box_style)




    def _on_export_clicked(self):
        """导出按钮点击事件"""
        if self._table.rowCount() == 0:
            QMessageBox.warning(self, "导出失败", "表格中没有数据可导出")
            logger.warning("导出失败: 表格为空")
            return
        
        # 显示导出格式选择对话框
        file_path, file_type = QFileDialog.getSaveFileName(
            self,
            "导出数据",
            f"history_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "Excel文件 (*.xlsx);;CSV文件 (*.csv);;JSON文件 (*.json)"
        )
        
        if not file_path:
            logger.info("导出已取消")
            return
        
        try:
            if file_path.endswith('.xlsx'):
                self._export_to_excel(file_path)
            elif file_path.endswith('.csv'):
                self._export_to_csv(file_path)
            elif file_path.endswith('.json'):
                self._export_to_json(file_path)
            else:
                QMessageBox.warning(self, "导出失败", "不支持的文件格式")
                return
            
            QMessageBox.information(self, "导出成功", f"数据已导出到: {file_path}")
            logger.info(f"数据导出成功: {file_path}")
        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"导出过程中出错: {str(e)}")
            logger.error(f"导出失败: {str(e)}", exc_info=True)
    
    def _export_to_csv(self, file_path: str):
        """导出为CSV格式
        
        Args:
            file_path: 文件路径
        """
        try:
            with open(file_path, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                
                # 写入表头
                headers = []
                for col in range(self._table.columnCount()):
                    header_item = self._table.horizontalHeaderItem(col)
                    if header_item:
                        headers.append(header_item.text())
                writer.writerow(headers)
                
                # 写入数据行
                for row in range(self._table.rowCount()):
                    row_data = []
                    for col in range(self._table.columnCount()):
                        item = self._table.item(row, col)
                        if item:
                            row_data.append(item.text())
                        else:
                            row_data.append('')
                    writer.writerow(row_data)
            
            logger.info(f"CSV导出成功: {file_path}")
        except Exception as e:
            logger.error(f"CSV导出失败: {str(e)}")
            raise
    
    def _export_to_excel(self, file_path: str):
        """导出为Excel格式
        
        Args:
            file_path: 文件路径
        """
        try:
            # 尝试导入openpyxl库
            try:
                from openpyxl import Workbook
                from openpyxl.styles import Font, PatternFill, Alignment
            except ImportError:
                # 如果没有安装openpyxl，提示用户
                QMessageBox.warning(
                    self,
                    "缺少依赖",
                    "需要安装openpyxl库才能导出Excel文件。\n"
                    "请运行: pip install openpyxl"
                )
                logger.warning("openpyxl库未安装")
                return
            
            # 创建工作簿
            wb = Workbook()
            ws = wb.active
            ws.title = "历史记录"
            
            # 写入表头
            headers = []
            for col in range(self._table.columnCount()):
                header_item = self._table.horizontalHeaderItem(col)
                if header_item:
                    headers.append(header_item.text())
            
            for col_idx, header in enumerate(headers, 1):
                cell = ws.cell(row=1, column=col_idx)
                cell.value = header
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(start_color="6366F1", end_color="6366F1", fill_type="solid")
                cell.alignment = Alignment(horizontal="center", vertical="center")
            
            # 写入数据行
            for row_idx in range(self._table.rowCount()):
                for col_idx in range(self._table.columnCount()):
                    item = self._table.item(row_idx, col_idx)
                    cell = ws.cell(row=row_idx + 2, column=col_idx + 1)
                    if item:
                        cell.value = item.text()
                    cell.alignment = Alignment(horizontal="left", vertical="center")
            
            # 调整列宽
            for col_idx in range(1, len(headers) + 1):
                ws.column_dimensions[chr(64 + col_idx)].width = 20
            
            # 保存文件
            wb.save(file_path)
            logger.info(f"Excel导出成功: {file_path}")
        except Exception as e:
            logger.error(f"Excel导出失败: {str(e)}")
            raise
    
    def _export_to_json(self, file_path: str):
        """导出为JSON格式
        
        Args:
            file_path: 文件路径
        """
        try:
            data = []
            
            # 获取表头
            headers = []
            for col in range(self._table.columnCount()):
                header_item = self._table.horizontalHeaderItem(col)
                if header_item:
                    headers.append(header_item.text())
            
            # 获取数据行
            for row in range(self._table.rowCount()):
                row_data = {}
                for col, header in enumerate(headers):
                    item = self._table.item(row, col)
                    if item:
                        row_data[header] = item.text()
                    else:
                        row_data[header] = ''
                data.append(row_data)
            
            # 写入JSON文件
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            logger.info(f"JSON导出成功: {file_path}")
        except Exception as e:
            logger.error(f"JSON导出失败: {str(e)}")
            raise

    def optimize_for_large_dataset(self, enable: bool = True):
        """优化表格以处理大数据集
        
        Args:
            enable: 是否启用优化
        """
        if enable:
            # 禁用排序以提高性能
            self._table.setSortingEnabled(False)
            
            # 设置固定行高以提高性能
            self._table.verticalHeader().setDefaultSectionSize(40)
            
            # 禁用自动调整大小
            self._table.horizontalHeader().setStretchLastSection(False)
            
            logger.info("已启用大数据集优化")
        else:
            # 恢复默认设置
            self._table.setSortingEnabled(True)
            logger.info("已禁用大数据集优化")
    
    def get_visible_row_range(self) -> Tuple[int, int]:
        """获取当前可见的行范围
        
        Returns:
            (first_visible_row, last_visible_row)
        """
        try:
            first_row = self._table.rowAt(0)
            last_row = self._table.rowAt(self._table.height())
            
            if first_row < 0:
                first_row = 0
            if last_row < 0:
                last_row = self._table.rowCount() - 1
            
            return first_row, last_row
        except Exception as e:
            logger.warning(f"获取可见行范围失败: {str(e)}")
            return 0, self._table.rowCount() - 1
