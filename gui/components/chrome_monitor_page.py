# -*- coding: utf-8 -*-
"""
Chrome风格实时监控页面

布局: 左70%视频画面+控制条, 右30%信息面板(检测状态/行为分布/专注率/实时告警)
"""

import time
from datetime import datetime
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QFileDialog, QSizePolicy,
                             QProgressBar, QScrollArea, QFrame)
from PyQt5.QtCore import pyqtSignal, Qt, QTimer
from PyQt5.QtGui import QImage, QPixmap, QPainter, QColor, QFont, QPen
import numpy as np
import math


class ChromeMonitorPage(QWidget):
    """Chrome风格实时监控页面
    
    Signals:
        start_clicked: 开始检测
        stop_clicked: 停止检测
        pause_clicked: 暂停/恢复检测
        source_changed(str, str): 视频源变更 (source_type, source_path)
    """
    
    start_clicked = pyqtSignal()
    stop_clicked = pyqtSignal()
    pause_clicked = pyqtSignal()
    source_changed = pyqtSignal(str, str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_running = False
        self._is_paused = False
        self._current_fps = 0
        self._total_students = 0
        self._attention_rate = 0.0
        self._alert_count = 0
        self._behavior_counts = {}
        self._alerts = []
        
        self._init_ui()
    
    def _init_ui(self):
        """初始化界面"""
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(16)
        
        # ========== 左侧: 视频区域 (70%) ==========
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(12)
        
        # 视频显示区域
        self._video_label = QLabel()
        self._video_label.setAlignment(Qt.AlignCenter)
        self._video_label.setMinimumSize(480, 360)
        self._video_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._video_label.setStyleSheet("""
            QLabel {
                background-color: #202124;
                border-radius: 8px;
                color: #5f6368;
                font-size: 16px;
            }
        """)
        self._video_label.setText("📹  请打开视频文件或摄像头")
        left_layout.addWidget(self._video_label, 1)
        
        # 控制条
        control_bar = self._create_control_bar()
        left_layout.addWidget(control_bar)
        
        main_layout.addWidget(left_panel, 7)
        
        # ========== 右侧: 信息面板 (30%) ==========
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        right_scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background: transparent;
            }
        """)
        
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(12)
        
        # 1. 检测状态卡片
        self._status_card = self._create_status_card()
        right_layout.addWidget(self._status_card)
        
        # 2. 行为分布卡片
        self._distribution_card = self._create_distribution_card()
        right_layout.addWidget(self._distribution_card)
        
        # 3. 课堂专注率卡片
        self._attention_card = self._create_attention_card()
        right_layout.addWidget(self._attention_card)
        
        # 4. 实时告警卡片
        self._alert_card = self._create_alert_card()
        right_layout.addWidget(self._alert_card)
        
        right_layout.addStretch()
        right_scroll.setWidget(right_panel)
        main_layout.addWidget(right_scroll, 3)
    
    def _create_card(self, title: str) -> tuple:
        """创建通用卡片容器, 返回 (card_widget, content_layout)"""
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
            }
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("""
            QLabel {
                font-size: 13px;
                font-weight: bold;
                color: #202124;
                border: none;
                background: transparent;
            }
        """)
        layout.addWidget(title_label)
        
        return card, layout
    
    def _create_control_bar(self) -> QWidget:
        """创建底部控制条"""
        bar = QFrame()
        bar.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
            }
        """)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)
        
        # 打开视频文件
        self._btn_open_file = QPushButton("📂 打开视频")
        self._btn_open_file.setCursor(Qt.PointingHandCursor)
        self._btn_open_file.clicked.connect(self._on_open_file)
        layout.addWidget(self._btn_open_file)
        
        # 打开摄像头
        self._btn_open_camera = QPushButton("📷 摄像头")
        self._btn_open_camera.setCursor(Qt.PointingHandCursor)
        self._btn_open_camera.clicked.connect(self._on_open_camera)
        layout.addWidget(self._btn_open_camera)
        
        layout.addSpacing(8)
        
        # 分隔线
        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        sep.setStyleSheet("QFrame { color: #e0e0e0; }")
        layout.addWidget(sep)
        
        layout.addSpacing(8)
        
        # 开始按钮
        self._btn_start = QPushButton("▶ 开始检测")
        self._btn_start.setProperty("cssClass", "primary")
        self._btn_start.setCursor(Qt.PointingHandCursor)
        self._btn_start.clicked.connect(self._on_start)
        layout.addWidget(self._btn_start)
        
        # 暂停按钮
        self._btn_pause = QPushButton("⏸ 暂停")
        self._btn_pause.setCursor(Qt.PointingHandCursor)
        self._btn_pause.setEnabled(False)
        self._btn_pause.clicked.connect(self._on_pause)
        layout.addWidget(self._btn_pause)
        
        # 停止按钮
        self._btn_stop = QPushButton("⏹ 停止")
        self._btn_stop.setCursor(Qt.PointingHandCursor)
        self._btn_stop.setEnabled(False)
        self._btn_stop.clicked.connect(self._on_stop)
        layout.addWidget(self._btn_stop)
        
        layout.addStretch()
        
        # 进度条
        self._progress_bar = QProgressBar()
        self._progress_bar.setFixedWidth(200)
        self._progress_bar.setFixedHeight(6)
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setValue(0)
        layout.addWidget(self._progress_bar)
        
        return bar
    
    def _create_status_card(self) -> QFrame:
        """检测状态卡片"""
        card, layout = self._create_card("检测状态")
        
        # 运行状态行
        status_row = QHBoxLayout()
        self._status_dot = QLabel("●")
        self._status_dot.setStyleSheet("QLabel { color: #bdc1c6; font-size: 12px; border: none; background: transparent; }")
        status_row.addWidget(self._status_dot)
        self._status_text = QLabel("未运行")
        self._status_text.setStyleSheet("QLabel { color: #5f6368; font-size: 13px; border: none; background: transparent; }")
        status_row.addWidget(self._status_text)
        status_row.addStretch()
        layout.addLayout(status_row)
        
        # FPS
        fps_row = QHBoxLayout()
        fps_lbl = QLabel("FPS")
        fps_lbl.setStyleSheet("QLabel { color: #5f6368; font-size: 12px; border: none; background: transparent; }")
        fps_row.addWidget(fps_lbl)
        fps_row.addStretch()
        self._fps_value = QLabel("0")
        self._fps_value.setStyleSheet("QLabel { color: #202124; font-size: 14px; font-weight: bold; border: none; background: transparent; }")
        fps_row.addWidget(self._fps_value)
        layout.addLayout(fps_row)
        
        # 检测人数
        count_row = QHBoxLayout()
        count_lbl = QLabel("检测人数")
        count_lbl.setStyleSheet("QLabel { color: #5f6368; font-size: 12px; border: none; background: transparent; }")
        count_row.addWidget(count_lbl)
        count_row.addStretch()
        self._student_count_value = QLabel("0")
        self._student_count_value.setStyleSheet("QLabel { color: #202124; font-size: 14px; font-weight: bold; border: none; background: transparent; }")
        count_row.addWidget(self._student_count_value)
        layout.addLayout(count_row)
        
        return card
    
    def _create_distribution_card(self) -> QFrame:
        """行为分布卡片（迷你环形图）"""
        card, layout = self._create_card("行为分布")
        
        # 环形图绘制区域
        self._donut_widget = DonutChartWidget()
        self._donut_widget.setFixedHeight(160)
        layout.addWidget(self._donut_widget)
        
        return card
    
    def _create_attention_card(self) -> QFrame:
        """课堂专注率卡片"""
        card, layout = self._create_card("课堂专注率")
        
        center_layout = QVBoxLayout()
        center_layout.setAlignment(Qt.AlignCenter)
        
        self._attention_label = QLabel("0.0%")
        self._attention_label.setAlignment(Qt.AlignCenter)
        self._attention_label.setStyleSheet("""
            QLabel {
                font-size: 32px;
                font-weight: bold;
                color: #1a73e8;
                border: none;
                background: transparent;
            }
        """)
        center_layout.addWidget(self._attention_label)
        
        sub_label = QLabel("举手 + 阅读 + 写作")
        sub_label.setAlignment(Qt.AlignCenter)
        sub_label.setStyleSheet("QLabel { color: #5f6368; font-size: 11px; border: none; background: transparent; }")
        center_layout.addWidget(sub_label)
        
        layout.addLayout(center_layout)
        
        return card
    
    def _create_alert_card(self) -> QFrame:
        """实时告警卡片"""
        card, layout = self._create_card("实时告警")
        
        self._alert_container = QVBoxLayout()
        self._alert_container.setSpacing(6)
        
        self._no_alert_label = QLabel("暂无告警")
        self._no_alert_label.setStyleSheet("QLabel { color: #bdc1c6; font-size: 12px; border: none; background: transparent; }")
        self._no_alert_label.setAlignment(Qt.AlignCenter)
        self._alert_container.addWidget(self._no_alert_label)
        
        layout.addLayout(self._alert_container)
        
        return card
    
    # ==================== 公共 API ====================
    
    def update_frame(self, frame: np.ndarray):
        """更新视频帧
        
        Args:
            frame: BGR格式的numpy数组
        """
        if frame is None or frame.size == 0:
            return
        h, w, ch = frame.shape
        bytes_per_line = ch * w
        qt_image = QImage(frame.data, w, h, bytes_per_line, QImage.Format_BGR888)
        pixmap = QPixmap.fromImage(qt_image)
        
        # 缩放以适应显示区域
        scaled = pixmap.scaled(
            self._video_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self._video_label.setPixmap(scaled)
    
    def update_metrics(self, total_students: int, attention_rate: float, alert_count: int):
        """更新侧栏指标
        
        Args:
            total_students: 学生总数
            attention_rate: 专注率(0-100)
            alert_count: 告警数
        """
        self._total_students = total_students
        self._attention_rate = attention_rate
        self._alert_count = alert_count
        
        self._student_count_value.setText(str(total_students))
        self._attention_label.setText(f"{attention_rate:.1f}%")
        
        # 根据专注率调整颜色
        if attention_rate >= 70:
            color = "#34a853"  # green
        elif attention_rate >= 50:
            color = "#fbbc04"  # yellow
        else:
            color = "#ea4335"  # red
        self._attention_label.setStyleSheet(f"""
            QLabel {{
                font-size: 32px; font-weight: bold; color: {color};
                border: none; background: transparent;
            }}
        """)
    
    def update_fps(self, fps: float):
        """更新FPS"""
        self._current_fps = fps
        self._fps_value.setText(f"{fps:.0f}")
    
    def update_behavior_distribution(self, distribution: dict):
        """更新行为分布
        
        Args:
            distribution: {行为名称: 人数} 字典
        """
        self._behavior_counts = distribution
        self._donut_widget.set_data(distribution)
    
    def add_alert(self, alert: dict):
        """添加告警信息
        
        Args:
            alert: {'time': str, 'message': str, 'level': str}
        """
        self._alerts.insert(0, alert)
        if len(self._alerts) > 20:
            self._alerts = self._alerts[:20]
        
        self._no_alert_label.hide()
        self._refresh_alert_list()
    
    def set_progress(self, value: int):
        """设置进度条 (0-100)"""
        self._progress_bar.setValue(value)
    
    def set_running_state(self, is_running: bool, is_paused: bool = False):
        """设置运行状态"""
        self._is_running = is_running
        self._is_paused = is_paused
        
        self._btn_start.setEnabled(not is_running)
        self._btn_pause.setEnabled(is_running)
        self._btn_stop.setEnabled(is_running)
        self._btn_open_file.setEnabled(not is_running)
        self._btn_open_camera.setEnabled(not is_running)
        
        if is_running:
            if is_paused:
                self._status_dot.setStyleSheet("QLabel { color: #fbbc04; font-size: 12px; border: none; background: transparent; }")
                self._status_text.setText("已暂停")
                self._btn_pause.setText("▶ 继续")
            else:
                self._status_dot.setStyleSheet("QLabel { color: #34a853; font-size: 12px; border: none; background: transparent; }")
                self._status_text.setText("运行中")
                self._btn_pause.setText("⏸ 暂停")
        else:
            self._status_dot.setStyleSheet("QLabel { color: #bdc1c6; font-size: 12px; border: none; background: transparent; }")
            self._status_text.setText("未运行")
            self._btn_pause.setText("⏸ 暂停")
    
    # ==================== 内部方法 ====================
    
    def _on_open_file(self):
        """打开视频文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择视频文件", "",
            "视频文件 (*.mp4 *.avi *.mov *.mkv);;所有文件 (*.*)"
        )
        if file_path:
            self.source_changed.emit("file", file_path)
    
    def _on_open_camera(self):
        """打开摄像头"""
        self.source_changed.emit("camera", "0")
    
    def _on_start(self):
        self.start_clicked.emit()
    
    def _on_pause(self):
        self.pause_clicked.emit()
    
    def _on_stop(self):
        self.stop_clicked.emit()
    
    def _refresh_alert_list(self):
        """刷新告警列表"""
        # 清除旧的告警标签（保留no_alert_label）
        while self._alert_container.count() > 1:
            item = self._alert_container.takeAt(1)
            if item.widget():
                item.widget().deleteLater()
        
        # 添加最近的告警
        for alert in self._alerts[:5]:
            level = alert.get('level', 'info')
            color_map = {'critical': '#ea4335', 'warning': '#fbbc04', 'info': '#1a73e8'}
            color = color_map.get(level, '#5f6368')
            
            alert_label = QLabel(f"⚠ {alert.get('time', '')} {alert.get('message', '')}")
            alert_label.setWordWrap(True)
            alert_label.setStyleSheet(f"""
                QLabel {{
                    color: {color};
                    font-size: 11px;
                    padding: 6px 8px;
                    background-color: #fef7e0;
                    border-radius: 4px;
                    border: none;
                }}
            """)
            self._alert_container.addWidget(alert_label)


class DonutChartWidget(QWidget):
    """迷你环形图组件"""
    
    COLORS = {
        '举手': '#4caf50',
        '阅读': '#00bcd4',
        '写作': '#ffeb3b',
        '使用手机': '#f44336',
        '低头': '#ff9800',
        '趴桌': '#9c27b0',
        # English key fallbacks
        'hand_up': '#4caf50',
        'reading': '#00bcd4',
        'writing': '#ffeb3b',
        'phone': '#f44336',
        'head_down': '#ff9800',
        'sleeping': '#9c27b0',
    }
    
    LABEL_MAP = {
        'hand_up': '举手', 'reading': '阅读', 'writing': '写作',
        'phone': '使用设备', 'head_down': '低头', 'sleeping': '趴桌',
    }
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = {}
    
    def set_data(self, data: dict):
        """设置数据 {行为名称: 人数}"""
        self._data = data
        self.update()
    
    def paintEvent(self, event):
        """绘制环形图"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        w, h = self.width(), self.height()
        center_x, center_y = w // 2, h // 2
        radius = min(w, h) // 2 - 30
        inner_radius = radius * 0.55
        
        total = sum(self._data.values()) if self._data else 0
        
        if total == 0:
            # 空状态
            painter.setPen(QPen(QColor("#e0e0e0"), 12))
            painter.drawEllipse(center_x - radius, center_y - radius, radius * 2, radius * 2)
            painter.setPen(QColor("#bdc1c6"))
            painter.setFont(QFont("Microsoft YaHei UI", 10))
            painter.drawText(self.rect(), Qt.AlignCenter, "暂无数据")
            return
        
        start_angle = 90 * 16  # 从顶部开始
        
        items = []
        for key, value in self._data.items():
            if value > 0:
                label = self.LABEL_MAP.get(key, key)
                color = self.COLORS.get(key, '#cccccc')
                items.append((label, value, color))
        
        # 绘制环形段
        rect_outer = (center_x - radius, center_y - radius, radius * 2, radius * 2)
        
        for label, value, color in items:
            span_angle = int(value / total * 360 * 16)
            
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(color))
            painter.drawPie(*rect_outer, start_angle, span_angle)
            
            start_angle += span_angle
        
        # 绘制内圆(镂空效果)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(
            int(center_x - inner_radius), int(center_y - inner_radius),
            int(inner_radius * 2), int(inner_radius * 2)
        )
        
        # 中心文字
        painter.setPen(QColor("#202124"))
        painter.setFont(QFont("Microsoft YaHei UI", 12, QFont.Bold))
        painter.drawText(self.rect(), Qt.AlignCenter, f"{total}")
        
        # 右侧图例
        legend_x = center_x + radius + 10
        legend_y = center_y - len(items) * 10
        painter.setFont(QFont("Microsoft YaHei UI", 9))
        
        for i, (label, value, color) in enumerate(items):
            y = legend_y + i * 20
            if y < 0 or y > h:
                continue
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(color))
            painter.drawRoundedRect(legend_x, y, 8, 8, 2, 2)
            painter.setPen(QColor("#5f6368"))
            pct = value / total * 100
            painter.drawText(legend_x + 12, y + 8, f"{label} {pct:.0f}%")
