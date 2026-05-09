"""
ClassroomAlertPanel组件 - 课堂整体告警面板

显示课堂整体告警信息（不针对个别学生）
支持3个优先级的不同显示样式、告警过滤和确认功能
"""

from PyQt5.QtWidgets import (QFrame, QVBoxLayout, QHBoxLayout, QLabel, 
                             QScrollArea, QWidget, QPushButton, QComboBox)
from PyQt5.QtCore import Qt, pyqtSignal
from datetime import datetime
from typing import Dict, List, Optional


class ClassroomAlert:
    """课堂整体告警数据类"""
    
    def __init__(self, alert_id: str, level: str, timestamp: datetime, 
                 message: str, alert_type: str, threshold_value: Optional[float] = None,
                 current_value: Optional[float] = None, details: Optional[dict] = None):
        """初始化告警
        
        Args:
            alert_id: 告警ID
            level: 告警级别 ("critical", "warning", "info")
            timestamp: 时间戳
            message: 告警消息
            alert_type: 告警类型 ("attention_rate", "behavior_distribution", "system_performance")
            threshold_value: 触发告警的阈值（可选）
            current_value: 当前值（可选）
            details: 详细信息（可选）
        """
        self.id = alert_id
        self.level = level
        self.timestamp = timestamp
        self.message = message
        self.alert_type = alert_type
        self.threshold_value = threshold_value
        self.current_value = current_value
        self.acknowledged = False
        self.details = details or {}
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'id': self.id,
            'level': self.level,
            'time': self.timestamp.strftime("%H:%M:%S"),
            'message': self.message,
            'type': self.alert_type,
            'threshold': self.threshold_value,
            'current': self.current_value,
            'acknowledged': self.acknowledged,
            'details': self.details
        }


class AlertItem(QFrame):
    """告警项组件"""
    
    # 信号
    acknowledge_clicked = pyqtSignal(str)  # 确认按钮点击信号，参数为告警ID
    
    def __init__(self, alert: ClassroomAlert):
        super().__init__()
        self.alert = alert
        self._init_ui()
    
    def _init_ui(self):
        """初始化界面"""
        level = self.alert.level
        
        # 级别样式配置
        level_styles = {
            'critical': {
                'bg': '#f8d7da',
                'border': '#dc3545',
                'time_color': '#721c24',
                'type_color': '#721c24',
                'msg_color': '#721c24',
                'btn_bg': '#dc3545',
                'btn_hover': '#c82333'
            },
            'warning': {
                'bg': '#fff3cd',
                'border': '#ffc107',
                'time_color': '#856404',
                'type_color': '#856404',
                'msg_color': '#856404',
                'btn_bg': '#ffc107',
                'btn_hover': '#e0a800'
            },
            'info': {
                'bg': '#d1ecf1',
                'border': '#17a2b8',
                'time_color': '#0c5460',
                'type_color': '#0c5460',
                'msg_color': '#0c5460',
                'btn_bg': '#17a2b8',
                'btn_hover': '#138496'
            }
        }
        
        style = level_styles.get(level, level_styles['info'])
        
        # 设置告警项样式
        self.setObjectName("alertItem")
        self.setProperty("level", level)
        self.setStyleSheet(f"""
            QFrame#alertItem {{
                background-color: {style['bg']};
                border-radius: 6px;
                border-left: 4px solid {style['border']};
                padding: 10px;
            }}
        """)
        
        # 如果已确认，使用灰色样式
        if self.alert.acknowledged:
            self.setStyleSheet(f"""
                QFrame#alertItem {{
                    background-color: #e9ecef;
                    border-radius: 6px;
                    border-left: 4px solid #6c757d;
                    padding: 10px;
                    opacity: 0.6;
                }}
            """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        
        # 头部行（时间、类型、确认按钮）
        header_layout = QHBoxLayout()
        header_layout.setSpacing(10)
        
        # 时间
        time_str = self.alert.timestamp.strftime("%H:%M:%S")
        time_label = QLabel(time_str)
        time_label.setStyleSheet(f"font-size: 11px; color: {style['time_color']}; font-weight: 500;")
        header_layout.addWidget(time_label)
        
        # 类型标签
        type_label = QLabel(self._get_type_display_name())
        type_label.setStyleSheet(f"font-size: 11px; color: {style['type_color']}; font-weight: 600;")
        header_layout.addWidget(type_label)
        
        header_layout.addStretch()
        
        # 确认按钮（仅未确认的告警显示）
        if not self.alert.acknowledged:
            ack_button = QPushButton("✓ 确认")
            ack_button.setFixedSize(60, 24)
            ack_button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {style['btn_bg']};
                    border: none;
                    border-radius: 4px;
                    color: #ffffff;
                    font-size: 10px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background-color: {style['btn_hover']};
                }}
            """)
            ack_button.clicked.connect(lambda: self.acknowledge_clicked.emit(self.alert.id))
            header_layout.addWidget(ack_button)
        
        layout.addLayout(header_layout)
        
        # 消息行
        message_label = QLabel(self.alert.message)
        message_label.setStyleSheet(f"font-size: 12px; color: {style['msg_color']};")
        message_label.setWordWrap(True)
        layout.addWidget(message_label)
        
        # 详细信息行（如果有阈值和当前值）
        if self.alert.threshold_value is not None and self.alert.current_value is not None:
            details_text = f"阈值: {self.alert.threshold_value:.1f}% | 当前: {self.alert.current_value:.1f}%"
            details_label = QLabel(details_text)
            details_label.setStyleSheet(f"font-size: 10px; color: {style['msg_color']}; font-style: italic;")
            layout.addWidget(details_label)
    
    def _get_type_display_name(self) -> str:
        """获取告警类型的显示名称"""
        type_names = {
            'attention_rate': '专注率告警',
            'behavior_distribution': '行为分布告警',
            'system_performance': '系统性能告警'
        }
        return type_names.get(self.alert.alert_type, '课堂告警')
    
    def mark_acknowledged(self):
        """标记为已确认"""
        self.alert.acknowledged = True
        # 更新样式为灰色
        self.setStyleSheet("""
            QFrame#alertItem {
                background-color: #e9ecef;
                border-radius: 6px;
                border-left: 4px solid #6c757d;
                padding: 10px;
                opacity: 0.6;
            }
        """)


class ClassroomAlertPanel(QFrame):
    """课堂整体告警面板 - 显示课堂整体告警信息
    
    特点：
    - 仅显示课堂整体告警，不针对个别学生
    - 支持3个优先级（critical, warning, info）
    - 支持告警过滤和确认功能
    - 自动归档超过100条的旧告警
    """
    
    # 信号
    alert_acknowledged = pyqtSignal(str)  # 告警确认信号，参数为告警ID
    
    # 最大告警数量
    MAX_ALERTS = 100
    
    def __init__(self):
        super().__init__()
        self.setObjectName("card")
        self.alerts: List[ClassroomAlert] = []  # 告警列表
        self._init_ui()
    
    def _init_ui(self):
        """初始化界面"""
        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        # 头部布局（标题 + 过滤器）
        header_layout = QHBoxLayout()
        header_layout.setSpacing(10)
        
        # 标题
        title_label = QLabel("⚠️ 课堂告警")
        title_label.setStyleSheet("font-size: 16px; font-weight: 600; color: #333333;")
        header_layout.addWidget(title_label)
        
        header_layout.addStretch()
        
        # 级别过滤器
        self.level_filter = QComboBox()
        self.level_filter.addItems(["全部", "严重", "警告", "信息"])
        self.level_filter.setFixedWidth(100)
        self.level_filter.setStyleSheet("""
            QComboBox {
                border: 1px solid #cccccc;
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 12px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 6px solid #666666;
                margin-right: 8px;
            }
        """)
        self.level_filter.currentTextChanged.connect(self._apply_filter)
        header_layout.addWidget(self.level_filter)
        
        # 清空按钮
        clear_button = QPushButton("清空")
        clear_button.setFixedSize(60, 28)
        clear_button.setStyleSheet("""
            QPushButton {
                background-color: #6c757d;
                border: none;
                border-radius: 4px;
                color: #ffffff;
                font-size: 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #5a6268;
            }
        """)
        clear_button.clicked.connect(self.clear_alerts)
        header_layout.addWidget(clear_button)
        
        main_layout.addLayout(header_layout)
        
        # 滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setMaximumHeight(300)
        
        # 设置滚动条样式
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QScrollBar:vertical {
                width: 6px;
                background-color: transparent;
            }
            QScrollBar::handle:vertical {
                background-color: #cccccc;
                border-radius: 3px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #999999;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
        """)
        
        # 告警列表容器
        self.alert_container = QWidget()
        self.alert_layout = QVBoxLayout(self.alert_container)
        self.alert_layout.setContentsMargins(0, 0, 0, 0)
        self.alert_layout.setSpacing(10)
        self.alert_layout.addStretch()
        
        scroll_area.setWidget(self.alert_container)
        main_layout.addWidget(scroll_area, 1)
    
    def add_classroom_alert(self, alert: ClassroomAlert):
        """添加课堂整体告警
        
        Args:
            alert: ClassroomAlert对象
        """
        # 添加到告警列表
        self.alerts.insert(0, alert)  # 最新的在前面
        
        # 创建告警项
        alert_item = AlertItem(alert)
        alert_item.acknowledge_clicked.connect(self.acknowledge_alert)
        
        # 插入到列表顶部（最新的在上面）
        self.alert_layout.insertWidget(0, alert_item)
        
        # 限制最大告警数量（自动归档）
        if len(self.alerts) > self.MAX_ALERTS:
            # 移除最旧的告警
            self.alerts.pop()
            # 移除最后一个widget（倒数第二个，因为最后一个是stretch）
            item = self.alert_layout.takeAt(self.alert_layout.count() - 2)
            if item and item.widget():
                item.widget().deleteLater()
    
    def add_alert(self, alert_dict: dict):
        """添加告警（从字典创建）
        
        Args:
            alert_dict: 告警数据字典，包含time, type, message, level等
        """
        # 生成告警ID
        alert_id = f"alert_{datetime.now().timestamp()}"
        
        # 解析时间
        time_str = alert_dict.get('time', datetime.now().strftime("%H:%M:%S"))
        try:
            timestamp = datetime.strptime(time_str, "%H:%M:%S")
            # 使用今天的日期
            timestamp = timestamp.replace(
                year=datetime.now().year,
                month=datetime.now().month,
                day=datetime.now().day
            )
        except:
            timestamp = datetime.now()
        
        # 创建ClassroomAlert对象
        alert = ClassroomAlert(
            alert_id=alert_id,
            level=alert_dict.get('level', 'info'),
            timestamp=timestamp,
            message=alert_dict.get('message', ''),
            alert_type=alert_dict.get('type', 'system_performance'),
            threshold_value=alert_dict.get('threshold'),
            current_value=alert_dict.get('current')
        )
        
        self.add_classroom_alert(alert)
    
    def clear_alerts(self):
        """清空所有告警"""
        # 清空告警列表
        self.alerts.clear()
        
        # 移除所有告警项（保留stretch）
        while self.alert_layout.count() > 1:
            item = self.alert_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
    
    def filter_alerts(self, level: str = None, start_time: datetime = None):
        """过滤告警
        
        Args:
            level: 告警级别（可选）
            start_time: 开始时间（可选）
        """
        # 重建告警列表
        self._rebuild_alert_list(level, start_time)
    
    def _apply_filter(self, filter_text: str):
        """应用过滤器
        
        Args:
            filter_text: 过滤器文本（"全部", "严重", "警告", "信息"）
        """
        level_map = {
            "全部": None,
            "严重": "critical",
            "警告": "warning",
            "信息": "info"
        }
        level = level_map.get(filter_text)
        self._rebuild_alert_list(level)
    
    def _rebuild_alert_list(self, level: str = None, start_time: datetime = None):
        """重建告警列表
        
        Args:
            level: 告警级别过滤（可选）
            start_time: 开始时间过滤（可选）
        """
        # 清除现有显示
        while self.alert_layout.count() > 1:
            item = self.alert_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # 过滤并重新添加告警
        for alert in self.alerts:
            # 应用过滤条件
            if level and alert.level != level:
                continue
            if start_time and alert.timestamp < start_time:
                continue
            
            # 创建告警项
            alert_item = AlertItem(alert)
            alert_item.acknowledge_clicked.connect(self.acknowledge_alert)
            self.alert_layout.insertWidget(self.alert_layout.count() - 1, alert_item)
    
    def acknowledge_alert(self, alert_id: str):
        """确认告警
        
        Args:
            alert_id: 告警ID
        """
        # 查找并标记告警为已确认
        for alert in self.alerts:
            if alert.id == alert_id:
                alert.acknowledged = True
                break
        
        # 重建列表以更新显示
        current_filter = self.level_filter.currentText()
        self._apply_filter(current_filter)
        
        # 发送信号
        self.alert_acknowledged.emit(alert_id)
    
    def get_alert_count(self) -> int:
        """获取告警总数
        
        Returns:
            int: 告警总数
        """
        return len(self.alerts)
    
    def get_unacknowledged_count(self) -> int:
        """获取未确认告警数
        
        Returns:
            int: 未确认告警数
        """
        return sum(1 for alert in self.alerts if not alert.acknowledged)
