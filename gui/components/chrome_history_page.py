# -*- coding: utf-8 -*-
"""
Chrome风格历史记录页面

布局: 顶部筛选栏 → 数据表格(斑马纹) → 底部分页控件
"""

from datetime import datetime, date
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QComboBox, QLineEdit, QDateEdit,
                             QTableWidget, QTableWidgetItem, QHeaderView,
                             QFrame, QSizePolicy, QAbstractItemView, QFileDialog,
                             QMessageBox)
from PyQt5.QtCore import pyqtSignal, Qt, QDate
from PyQt5.QtGui import QColor


class ChromeHistoryPage(QWidget):
    """Chrome风格历史记录页面
    
    Signals:
        filter_requested(dict): 筛选请求 {start_date, end_date, behavior_type, keyword}
        export_requested: 导出请求
    """
    
    filter_requested = pyqtSignal(dict)
    export_requested = pyqtSignal()
    
    PAGE_SIZE = 15
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._all_records = []
        self._filtered_records = []
        self._current_page = 1
        self._total_pages = 1
        
        self._init_ui()
    
    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(12)
        
        # ========== 筛选栏 ==========
        filter_bar = QFrame()
        filter_bar.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
            }
        """)
        filter_layout = QHBoxLayout(filter_bar)
        filter_layout.setContentsMargins(16, 10, 16, 10)
        filter_layout.setSpacing(10)
        
        # 开始日期
        filter_layout.addWidget(self._label("开始日期"))
        self._date_start = QDateEdit()
        self._date_start.setCalendarPopup(True)
        self._date_start.setDate(QDate.currentDate().addDays(-30))
        self._date_start.setDisplayFormat("yyyy-MM-dd")
        filter_layout.addWidget(self._date_start)
        
        # 结束日期
        filter_layout.addWidget(self._label("结束日期"))
        self._date_end = QDateEdit()
        self._date_end.setCalendarPopup(True)
        self._date_end.setDate(QDate.currentDate())
        self._date_end.setDisplayFormat("yyyy-MM-dd")
        filter_layout.addWidget(self._date_end)
        
        # 行为筛选
        self._behavior_filter = QComboBox()
        self._behavior_filter.addItems(["全部行为", "举手", "阅读", "写作", "使用设备", "低头", "趴桌"])
        filter_layout.addWidget(self._behavior_filter)
        
        # 搜索框
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("🔍 搜索...")
        self._search_input.setFixedWidth(150)
        filter_layout.addWidget(self._search_input)
        
        # 查询按钮
        btn_query = QPushButton("查询")
        btn_query.setProperty("cssClass", "primary")
        btn_query.setCursor(Qt.PointingHandCursor)
        btn_query.clicked.connect(self._on_query)
        filter_layout.addWidget(btn_query)
        
        # 重置按钮
        btn_reset = QPushButton("重置")
        btn_reset.setCursor(Qt.PointingHandCursor)
        btn_reset.clicked.connect(self._on_reset)
        filter_layout.addWidget(btn_reset)
        
        filter_layout.addStretch()
        
        # 导出按钮
        btn_export = QPushButton("📥 导出Excel")
        btn_export.setCursor(Qt.PointingHandCursor)
        btn_export.clicked.connect(self.export_requested.emit)
        filter_layout.addWidget(btn_export)
        
        main_layout.addWidget(filter_bar)
        
        # ========== 数据表格 ==========
        self._table = QTableWidget()
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._table.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                gridline-color: #f1f3f4;
            }
            QTableWidget::item {
                padding: 8px;
            }
            QTableWidget::item:alternate {
                background-color: #f8f9fa;
            }
        """)
        
        # 设置表头
        headers = ["序号", "检测时间", "检测人数", "专注率", "举手", "阅读", "写作", "使用设备", "低头", "趴桌"]
        self._table.setColumnCount(len(headers))
        self._table.setHorizontalHeaderLabels(headers)
        
        main_layout.addWidget(self._table, 1)
        
        # ========== 分页栏 ==========
        pager = QFrame()
        pager.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
            }
        """)
        pager_layout = QHBoxLayout(pager)
        pager_layout.setContentsMargins(16, 8, 16, 8)
        
        self._total_label = QLabel("共 0 条记录")
        self._total_label.setStyleSheet("QLabel { color: #5f6368; font-size: 12px; border: none; }")
        pager_layout.addWidget(self._total_label)
        
        pager_layout.addStretch()
        
        self._btn_prev = QPushButton("上一页")
        self._btn_prev.setCursor(Qt.PointingHandCursor)
        self._btn_prev.clicked.connect(self._on_prev_page)
        pager_layout.addWidget(self._btn_prev)
        
        self._page_label = QLabel("1 / 1")
        self._page_label.setStyleSheet("QLabel { color: #202124; font-size: 13px; padding: 0 12px; border: none; }")
        pager_layout.addWidget(self._page_label)
        
        self._btn_next = QPushButton("下一页")
        self._btn_next.setCursor(Qt.PointingHandCursor)
        self._btn_next.clicked.connect(self._on_next_page)
        pager_layout.addWidget(self._btn_next)
        
        main_layout.addWidget(pager)
    
    def _label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("QLabel { color: #5f6368; font-size: 12px; }")
        return lbl
    
    # ==================== 公共 API ====================
    
    def set_records(self, records: list):
        """设置历史记录数据
        
        Args:
            records: [{time, total, attention_rate, hand_up, reading, writing, phone, head_down, sleeping}]
        """
        self._all_records = records
        self._filtered_records = records
        self._current_page = 1
        self._update_table()
    
    def add_record(self, record: dict):
        """实时添加一条记录"""
        self._all_records.insert(0, record)
        self._filtered_records = self._all_records
        self._update_table()
    
    # ==================== 内部方法 ====================
    
    def _update_table(self):
        """刷新表格显示"""
        records = self._filtered_records
        total = len(records)
        self._total_pages = max(1, (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        self._current_page = min(self._current_page, self._total_pages)
        
        start = (self._current_page - 1) * self.PAGE_SIZE
        end = min(start + self.PAGE_SIZE, total)
        page_records = records[start:end]
        
        self._table.setRowCount(len(page_records))
        
        for row, rec in enumerate(page_records):
            idx = start + row + 1
            self._table.setItem(row, 0, self._center_item(str(idx)))
            self._table.setItem(row, 1, self._center_item(rec.get('time', '')))
            self._table.setItem(row, 2, self._center_item(str(rec.get('total', 0))))
            
            rate = rec.get('attention_rate', 0)
            rate_item = self._center_item(f"{rate:.1f}%")
            if rate >= 70:
                rate_item.setForeground(QColor("#34a853"))
            elif rate < 50:
                rate_item.setForeground(QColor("#ea4335"))
            self._table.setItem(row, 3, rate_item)
            
            self._table.setItem(row, 4, self._center_item(str(rec.get('hand_up', 0))))
            self._table.setItem(row, 5, self._center_item(str(rec.get('reading', 0))))
            self._table.setItem(row, 6, self._center_item(str(rec.get('writing', 0))))
            self._table.setItem(row, 7, self._center_item(str(rec.get('phone', 0))))
            self._table.setItem(row, 8, self._center_item(str(rec.get('head_down', 0))))
            self._table.setItem(row, 9, self._center_item(str(rec.get('sleeping', 0))))
        
        # 更新分页信息
        self._total_label.setText(f"共 {total} 条记录")
        self._page_label.setText(f"{self._current_page} / {self._total_pages}")
        self._btn_prev.setEnabled(self._current_page > 1)
        self._btn_next.setEnabled(self._current_page < self._total_pages)
    
    def _center_item(self, text: str) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setTextAlignment(Qt.AlignCenter)
        return item
    
    def _on_query(self):
        filters = {
            'start_date': self._date_start.date().toString("yyyy-MM-dd"),
            'end_date': self._date_end.date().toString("yyyy-MM-dd"),
            'behavior_type': self._behavior_filter.currentText(),
            'keyword': self._search_input.text().strip(),
        }
        self.filter_requested.emit(filters)
    
    def _on_reset(self):
        self._date_start.setDate(QDate.currentDate().addDays(-30))
        self._date_end.setDate(QDate.currentDate())
        self._behavior_filter.setCurrentIndex(0)
        self._search_input.clear()
        self._filtered_records = self._all_records
        self._current_page = 1
        self._update_table()
    
    def _on_prev_page(self):
        if self._current_page > 1:
            self._current_page -= 1
            self._update_table()
    
    def _on_next_page(self):
        if self._current_page < self._total_pages:
            self._current_page += 1
            self._update_table()
