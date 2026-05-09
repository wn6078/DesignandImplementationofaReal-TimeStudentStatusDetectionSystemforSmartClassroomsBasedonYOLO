"""
历史数据表格组件
显示历史记录，支持时间范围筛选
"""

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, 
                             QTableWidget, QTableWidgetItem, QComboBox, 
                             QPushButton, QLabel, QHeaderView)
from PyQt5.QtCore import Qt, pyqtSignal


class HistoryTable(QWidget):
    """历史数据表格"""
    
    # 信号
    time_range_changed = pyqtSignal(str)  # 时间范围改变信号
    refresh_clicked = pyqtSignal()        # 刷新按钮点击信号
    
    def __init__(self):
        super().__init__()
        self.init_ui()
    
    def init_ui(self):
        """初始化界面"""
        # 主布局
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 顶部工具栏
        toolbar = self._create_toolbar()
        layout.addWidget(toolbar)
        
        # 表格
        self.table = self._create_table()
        layout.addWidget(self.table)
    
    def _create_toolbar(self) -> QWidget:
        """创建工具栏
        
        Returns:
            QWidget: 工具栏组件
        """
        toolbar = QWidget()
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setSpacing(15)
        toolbar_layout.setContentsMargins(0, 0, 0, 0)
        
        # 标签
        label = QLabel("时间范围：")
        label.setStyleSheet("font-size: 14px; color: #333333;")
        toolbar_layout.addWidget(label)
        
        # 时间范围下拉框
        self.time_range_combo = QComboBox()
        self.time_range_combo.setObjectName("timeRangeCombo")
        self.time_range_combo.addItems([
            "最近1小时",
            "最近6小时",
            "最近24小时"
        ])
        self.time_range_combo.setCurrentIndex(2)  # 默认选择"最近24小时"
        self.time_range_combo.setMinimumWidth(150)
        self.time_range_combo.setStyleSheet("""
            QComboBox {
                background-color: #ffffff;
                border: 1px solid #dddddd;
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 13px;
            }
            QComboBox:hover {
                border-color: #667eea;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #666666;
                margin-right: 5px;
            }
        """)
        self.time_range_combo.currentTextChanged.connect(self.time_range_changed.emit)
        toolbar_layout.addWidget(self.time_range_combo)
        
        # 刷新按钮
        self.refresh_button = QPushButton("🔄 刷新")
        self.refresh_button.setObjectName("refreshButton")
        self.refresh_button.setStyleSheet("""
            QPushButton {
                background-color: #667eea;
                border: none;
                border-radius: 6px;
                color: #ffffff;
                padding: 8px 16px;
                font-size: 13px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #7a8eff;
            }
            QPushButton:pressed {
                background-color: #5568d3;
            }
        """)
        self.refresh_button.clicked.connect(self.refresh_clicked.emit)
        toolbar_layout.addWidget(self.refresh_button)
        
        # 弹簧，将控件推到左侧
        toolbar_layout.addStretch()
        
        return toolbar
    
    def _create_table(self) -> QTableWidget:
        """创建表格
        
        Returns:
            QTableWidget: 表格组件
        """
        table = QTableWidget()
        table.setObjectName("historyTable")
        
        # 设置列数和列标题
        columns = ["时间", "总人数", "专注", "走神", "低头", "举手", "看手机", "睡觉"]
        table.setColumnCount(len(columns))
        table.setHorizontalHeaderLabels(columns)
        
        # 设置表格样式
        table.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                gridline-color: #eeeeee;
                border: none;
                border-radius: 6px;
            }
            QTableWidget::item {
                padding: 12px 15px;
                border-bottom: 1px solid #eeeeee;
            }
            QTableWidget::item:hover {
                background-color: #f8f9fa;
            }
            QTableWidget::item:selected {
                background-color: #e3e7ff;
                color: #333333;
            }
            QHeaderView::section {
                background-color: #f8f9fa;
                color: #333333;
                padding: 12px 15px;
                border: none;
                border-bottom: 2px solid #eeeeee;
                font-weight: 600;
                font-size: 13px;
            }
        """)
        
        # 设置表格属性
        table.setAlternatingRowColors(False)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setSelectionMode(QTableWidget.SingleSelection)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        
        # 设置列宽模式
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)  # 时间列自动拉伸
        for i in range(1, len(columns)):
            header.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        
        # 设置最小高度
        table.setMinimumHeight(300)
        
        return table
    
    def set_data(self, records: list):
        """设置表格数据
        
        Args:
            records: 历史记录列表，格式：
                [
                    {
                        'time': '2024-01-15 10:30:00',
                        'total': 20,
                        'focused': 10,
                        'distracted': 5,
                        'head_down': 2,
                        'hand_raised': 2,
                        'phone': 1,
                        'sleeping': 0
                    },
                    ...
                ]
        """
        # 清空现有数据
        self.table.setRowCount(0)
        
        if not records:
            return
        
        # 设置行数
        self.table.setRowCount(len(records))
        
        # 填充数据
        for row, record in enumerate(records):
            # 时间
            time_item = QTableWidgetItem(record.get('time', ''))
            time_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 0, time_item)
            
            # 总人数
            total_item = QTableWidgetItem(str(record.get('total', 0)))
            total_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 1, total_item)
            
            # 专注
            focused_item = QTableWidgetItem(str(record.get('focused', 0)))
            focused_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 2, focused_item)
            
            # 走神
            distracted_item = QTableWidgetItem(str(record.get('distracted', 0)))
            distracted_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 3, distracted_item)
            
            # 低头
            head_down_item = QTableWidgetItem(str(record.get('head_down', 0)))
            head_down_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 4, head_down_item)
            
            # 举手
            hand_raised_item = QTableWidgetItem(str(record.get('hand_raised', 0)))
            hand_raised_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 5, hand_raised_item)
            
            # 看手机
            phone_item = QTableWidgetItem(str(record.get('phone', 0)))
            phone_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 6, phone_item)
            
            # 睡觉
            sleeping_item = QTableWidgetItem(str(record.get('sleeping', 0)))
            sleeping_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 7, sleeping_item)
