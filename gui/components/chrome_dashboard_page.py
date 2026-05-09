# -*- coding: utf-8 -*-
"""
Chrome风格数据分析页面

布局: 顶部4指标卡片 → 中部双图表(折线+环形) → 底部学生个体分析+导出
"""

from datetime import datetime
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QComboBox, QFrame, QSizePolicy,
                             QFileDialog, QScrollArea)
from PyQt5.QtCore import pyqtSignal, Qt
from PyQt5.QtGui import QPainter, QColor, QFont, QPen
import math


class ChromeDashboardPage(QWidget):
    """Chrome风格数据分析页面
    
    Signals:
        student_selected(int): 学生被选中
        export_clicked: 导出按钮被点击
    """
    
    student_selected = pyqtSignal(int)
    export_clicked = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._history_data = []  # [{time, attention_rate, hand_up, reading, ...}]
        self._behavior_totals = {}
        self._total_students = 0
        self._attention_rate = 0.0
        self._alert_count = 0
        self._detection_duration = "00:00:00"
        
        self._init_ui()
    
    def _init_ui(self):
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        container = QWidget()
        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(16)
        
        # ========== 1. 顶部指标卡片 ==========
        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(12)
        
        self._card_students = self._create_metric_card("检测总人数", "0", "#1a73e8", "👥")
        self._card_attention = self._create_metric_card("课堂专注率", "0.0%", "#34a853", "🎯")
        self._card_alerts = self._create_metric_card("告警次数", "0", "#fbbc04", "⚠")
        self._card_duration = self._create_metric_card("检测时长", "00:00:00", "#9c27b0", "⏱")
        
        metrics_row.addWidget(self._card_students)
        metrics_row.addWidget(self._card_attention)
        metrics_row.addWidget(self._card_alerts)
        metrics_row.addWidget(self._card_duration)
        main_layout.addLayout(metrics_row)
        
        # ========== 2. 双图表区域 ==========
        charts_row = QHBoxLayout()
        charts_row.setSpacing(12)
        
        # 左: 行为变化趋势折线图
        line_card = QFrame()
        line_card.setStyleSheet(self._card_style())
        line_layout = QVBoxLayout(line_card)
        line_layout.setContentsMargins(16, 14, 16, 14)
        
        line_title = QLabel("📈 行为变化趋势")
        line_title.setStyleSheet("QLabel { font-size: 14px; font-weight: bold; color: #202124; border: none; }")
        line_layout.addWidget(line_title)
        
        self._line_chart = LineChartWidget()
        self._line_chart.setMinimumHeight(250)
        line_layout.addWidget(self._line_chart)
        
        charts_row.addWidget(line_card, 6)
        
        # 右: 行为分布环形图
        pie_card = QFrame()
        pie_card.setStyleSheet(self._card_style())
        pie_layout = QVBoxLayout(pie_card)
        pie_layout.setContentsMargins(16, 14, 16, 14)
        
        pie_title = QLabel("📊 行为分布统计")
        pie_title.setStyleSheet("QLabel { font-size: 14px; font-weight: bold; color: #202124; border: none; }")
        pie_layout.addWidget(pie_title)
        
        self._pie_chart = PieChartWidget()
        self._pie_chart.setMinimumHeight(250)
        pie_layout.addWidget(self._pie_chart)
        
        charts_row.addWidget(pie_card, 4)
        
        main_layout.addLayout(charts_row)
        
        # ========== 3. 底部: 学生个体分析 + 导出 ==========
        bottom_card = QFrame()
        bottom_card.setStyleSheet(self._card_style())
        bottom_layout = QVBoxLayout(bottom_card)
        bottom_layout.setContentsMargins(16, 14, 16, 14)
        
        bottom_header = QHBoxLayout()
        bottom_title = QLabel("👤 学生个体分析")
        bottom_title.setStyleSheet("QLabel { font-size: 14px; font-weight: bold; color: #202124; border: none; }")
        bottom_header.addWidget(bottom_title)
        
        self._student_selector = QComboBox()
        self._student_selector.setFixedWidth(160)
        self._student_selector.addItem("选择学生...")
        self._student_selector.currentIndexChanged.connect(self._on_student_selected)
        bottom_header.addWidget(self._student_selector)
        
        bottom_header.addStretch()
        
        self._btn_export = QPushButton("📥 导出Excel")
        self._btn_export.setProperty("cssClass", "primary")
        self._btn_export.setCursor(Qt.PointingHandCursor)
        self._btn_export.clicked.connect(self.export_clicked.emit)
        bottom_header.addWidget(self._btn_export)
        
        bottom_layout.addLayout(bottom_header)
        
        # 空白提示（未选学生时显示）
        self._student_info_label = QLabel("请选择一个学生查看其行为时间轴")
        self._student_info_label.setStyleSheet("QLabel { color: #5f6368; font-size: 12px; padding: 20px; border: none; }")
        self._student_info_label.setAlignment(Qt.AlignCenter)
        bottom_layout.addWidget(self._student_info_label)
        
        # 学生个体行为面板（选中学生后显示）
        self._student_panel = StudentBehaviorPanel()
        self._student_panel.setVisible(False)
        bottom_layout.addWidget(self._student_panel)
        
        main_layout.addWidget(bottom_card)
        main_layout.addStretch()
        
        scroll.setWidget(container)
        
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
    
    def _card_style(self) -> str:
        return """
            QFrame {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
            }
        """
    
    def _create_metric_card(self, label: str, value: str, color: str, icon: str) -> QFrame:
        """创建指标摘要卡片"""
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-left: 4px solid {color};
                border-radius: 8px;
            }}
        """)
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        card.setFixedHeight(90)
        
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)
        
        # 标签行
        header = QHBoxLayout()
        icon_lbl = QLabel(icon)
        icon_lbl.setStyleSheet("QLabel { font-size: 18px; border: none; background: transparent; }")
        header.addWidget(icon_lbl)
        label_lbl = QLabel(label)
        label_lbl.setStyleSheet("QLabel { font-size: 12px; color: #5f6368; border: none; background: transparent; }")
        header.addWidget(label_lbl)
        header.addStretch()
        layout.addLayout(header)
        
        # 数值
        value_lbl = QLabel(value)
        value_lbl.setObjectName(f"metric_{label}")
        value_lbl.setStyleSheet(f"QLabel {{ font-size: 24px; font-weight: bold; color: {color}; border: none; background: transparent; }}")
        layout.addWidget(value_lbl)
        
        # 保存引用
        card._value_label = value_lbl
        
        return card
    
    # ==================== 公共 API ====================
    
    def update_metrics(self, total_students: int = None, attention_rate: float = None,
                       alert_count: int = None, duration: str = None):
        """更新顶部指标卡片"""
        if total_students is not None:
            self._total_students = total_students
            self._card_students._value_label.setText(str(total_students))
            
        if attention_rate is not None:
            self._attention_rate = attention_rate
            self._card_attention._value_label.setText(f"{attention_rate:.1f}%")
            
        if alert_count is not None:
            self._alert_count = alert_count
            self._card_alerts._value_label.setText(str(alert_count))
            
        if duration is not None:
            self._detection_duration = duration
            self._card_duration._value_label.setText(self._detection_duration)
    
    def update_behavior_trend(self, history_data: list):
        """更新行为变化趋势图
        
        Args:
            history_data: [{time, hand_up, reading, writing, phone, head_down, sleeping}]
        """
        self._history_data = history_data
        self._line_chart.set_data(history_data)
    
    def update_behavior_distribution(self, distribution: dict):
        """更新行为分布图
        
        Args:
            distribution: {行为名称: 人数或百分比}
        """
        self._behavior_totals = distribution
        self._pie_chart.set_data(distribution)
    
    def update_student_list(self, student_ids: list):
        """更新学生选择列表"""
        self._student_selector.clear()
        self._student_selector.addItem("选择学生...")
        for sid in student_ids:
            self._student_selector.addItem(f"学生 #{sid}", sid)
    
    def _on_student_selected(self, index):
        if index > 0:
            sid = self._student_selector.itemData(index)
            if sid is not None:
                self.student_selected.emit(sid)
        else:
            # 恢复空白提示
            self._student_panel.setVisible(False)
            self._student_info_label.setVisible(True)

    def update_student_detail(self, student_stats: dict, behavior_history: list):
        """更新学生个体分析面板
        
        Args:
            student_stats: get_student_statistics() 返回的字典
            behavior_history: [(timestamp, behavior_name), ...] 列表（最近 N 条）
        """
        self._student_info_label.setVisible(False)
        self._student_panel.setVisible(True)
        self._student_panel.refresh(student_stats, behavior_history)


class LineChartWidget(QWidget):
    """行为变化趋势折线图"""
    
    BEHAVIOR_COLORS = {
        'hand_up': ('#4caf50', '举手'), 'reading': ('#00bcd4', '阅读'),
        'writing': ('#8bc34a', '写作'), 'phone': ('#f44336', '使用设备'),
        'head_down': ('#ff9800', '低头'), 'sleeping': ('#9c27b0', '趴桌'),
    }
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = []
    
    def set_data(self, data: list):
        self._data = data[-20:]  # 最多显示20个数据点
        self.update()
    
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        w, h = self.width(), self.height()
        margin_l, margin_r, margin_t, margin_b = 50, 20, 20, 60
        chart_w = w - margin_l - margin_r
        chart_h = h - margin_t - margin_b
        
        # 背景
        painter.fillRect(self.rect(), QColor("#ffffff"))
        
        if not self._data or len(self._data) < 2:
            painter.setPen(QColor("#bdc1c6"))
            painter.setFont(QFont("Microsoft YaHei UI", 11))
            painter.drawText(self.rect(), Qt.AlignCenter, "等待数据...")
            return
        
        n = len(self._data)
        
        # 找最大值
        max_val = 1
        for key in self.BEHAVIOR_COLORS:
            for point in self._data:
                val = point.get(key, 0)
                if val > max_val:
                    max_val = val
        max_val = max(max_val, 5)
        
        # 绘制网格线
        painter.setPen(QPen(QColor("#f1f3f4"), 1))
        for i in range(5):
            y = margin_t + chart_h * i / 4
            painter.drawLine(margin_l, int(y), w - margin_r, int(y))
        
        # Y轴标签
        painter.setPen(QColor("#5f6368"))
        painter.setFont(QFont("Microsoft YaHei UI", 9))
        for i in range(5):
            y = margin_t + chart_h * i / 4
            val = max_val * (4 - i) / 4
            painter.drawText(5, int(y) + 4, f"{val:.0f}")
        
        # X轴标签(时间)
        for i, point in enumerate(self._data):
            x = margin_l + chart_w * i / (n - 1)
            if i % max(1, n // 6) == 0:
                y_pos = margin_t + chart_h + 15
                painter.drawText(int(x) - 20, int(y_pos), point.get('time', ''))
        
        # 绘制折线
        for key, (color, label) in self.BEHAVIOR_COLORS.items():
            painter.setPen(QPen(QColor(color), 2))
            points = []
            for i, point in enumerate(self._data):
                val = point.get(key, 0)
                x = margin_l + chart_w * i / (n - 1)
                y = margin_t + chart_h * (1 - val / max_val)
                points.append((int(x), int(y)))
            
            for i in range(len(points) - 1):
                painter.drawLine(points[i][0], points[i][1], points[i+1][0], points[i+1][1])
        
        # 图例
        legend_x = margin_l
        legend_y = h - 25
        painter.setFont(QFont("Microsoft YaHei UI", 8))
        for key, (color, label) in self.BEHAVIOR_COLORS.items():
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(color))
            painter.drawRoundedRect(legend_x, legend_y, 8, 8, 2, 2)
            painter.setPen(QColor("#5f6368"))
            painter.drawText(legend_x + 11, legend_y + 8, label)
            legend_x += 60


class PieChartWidget(QWidget):
    """行为分布环形图"""
    
    COLORS = {
        '举手': '#4caf50', '阅读': '#00bcd4', '写作': '#8bc34a',
        '使用手机': '#f44336', '使用设备': '#f44336', '低头': '#ff9800', '趴桌': '#9c27b0',
        'hand_up': '#4caf50', 'reading': '#00bcd4', 'writing': '#8bc34a',
        'phone': '#f44336', 'head_down': '#ff9800', 'sleeping': '#9c27b0',
    }
    
    LABEL_MAP = {
        'hand_up': '举手', 'reading': '阅读', 'writing': '写作',
        'phone': '使用设备', 'head_down': '低头', 'sleeping': '趴桌',
    }
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = {}
    
    def set_data(self, data: dict):
        self._data = data
        self.update()
    
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        w, h = self.width(), self.height()
        
        # 环形图在左半区域
        chart_cx = w // 3
        chart_cy = h // 2
        radius = min(w // 3, h // 2) - 20
        inner_radius = radius * 0.5
        
        total = sum(v for v in self._data.values() if isinstance(v, (int, float)))
        
        if total == 0:
            painter.setPen(QColor("#bdc1c6"))
            painter.setFont(QFont("Microsoft YaHei UI", 11))
            painter.drawText(self.rect(), Qt.AlignCenter, "暂无数据")
            return
        
        # 准备数据
        items = []
        for key, value in self._data.items():
            if value > 0:
                label = self.LABEL_MAP.get(key, key)
                color = self.COLORS.get(key, '#cccccc')
                items.append((label, value, color))
        
        # 绘制饼图
        start_angle = 90 * 16
        rect = (chart_cx - radius, chart_cy - radius, radius * 2, radius * 2)
        
        for label, value, color in items:
            span = int(value / total * 360 * 16)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(color))
            painter.drawPie(*rect, start_angle, span)
            start_angle += span
        
        # 内圆
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(
            int(chart_cx - inner_radius), int(chart_cy - inner_radius),
            int(inner_radius * 2), int(inner_radius * 2)
        )
        
        # 右侧图例
        legend_x = w // 2 + 20
        legend_start_y = max(20, chart_cy - len(items) * 14)
        painter.setFont(QFont("Microsoft YaHei UI", 10))
        
        for i, (label, value, color) in enumerate(items):
            y = legend_start_y + i * 28
            pct = value / total * 100
            
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(color))
            painter.drawRoundedRect(legend_x, y + 2, 12, 12, 3, 3)
            
            painter.setPen(QColor("#202124"))
            painter.drawText(legend_x + 18, y + 13, f"{label}")
            
            painter.setPen(QColor("#5f6368"))
            painter.drawText(legend_x + 80, y + 13, f"{pct:.1f}%")


# ===================================================================
# 学生个体行为分析面板组件
# ===================================================================

class BehaviorBarWidget(QWidget):
    """行为占比水平条形图"""
    
    BEHAVIOR_COLORS = {
        '举手':     '#4caf50',
        '阅读':     '#00bcd4',
        '写作':     '#8bc34a',
        '使用手机': '#f44336',
        '低头':     '#ff9800',
        '趴桌':     '#9c27b0',
    }
    BEHAVIOR_ORDER = ['举手', '阅读', '写作', '使用手机', '低头', '趴桌']
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = {}   # {name: percentage(0-100)}
        self.setMinimumHeight(160)
    
    def set_data(self, data: dict):
        """data: {行为名称: 百分比(0-100)}"""
        self._data = data
        self.update()
    
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        w, h = self.width(), self.height()
        painter.fillRect(self.rect(), QColor('#ffffff'))
        
        if not self._data:
            painter.setPen(QColor('#bdc1c6'))
            painter.setFont(QFont('Microsoft YaHei UI', 10))
            painter.drawText(self.rect(), Qt.AlignCenter, '暂无数据')
            return
        
        label_w = 70
        pct_w = 45
        bar_l = label_w + 8
        bar_r = w - pct_w - 8
        bar_w = max(bar_r - bar_l, 1)
        row_h = h / len(self.BEHAVIOR_ORDER)
        
        painter.setFont(QFont('Microsoft YaHei UI', 10))
        
        for idx, name in enumerate(self.BEHAVIOR_ORDER):
            pct = self._data.get(name, 0.0)
            color = QColor(self.BEHAVIOR_COLORS.get(name, '#cccccc'))
            cy = idx * row_h + row_h / 2
            
            # 行为名称
            painter.setPen(QColor('#5f6368'))
            painter.drawText(0, int(cy - row_h / 2 + 4), label_w, int(row_h - 8),
                             Qt.AlignRight | Qt.AlignVCenter, name)
            
            # 背景轨道
            track_y = int(cy - 7)
            track_h = 14
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor('#f1f3f4'))
            painter.drawRoundedRect(bar_l, track_y, bar_w, track_h, 7, 7)
            
            # 进度条
            filled_w = int(bar_w * pct / 100)
            if filled_w > 0:
                painter.setBrush(color)
                painter.drawRoundedRect(bar_l, track_y, filled_w, track_h, 7, 7)
            
            # 百分比文字
            painter.setPen(QColor('#202124'))
            painter.drawText(bar_r + 6, int(cy - row_h / 2 + 4), pct_w, int(row_h - 8),
                             Qt.AlignLeft | Qt.AlignVCenter, f'{pct:.1f}%')


class BehaviorTimelineWidget(QWidget):
    """行为时间轴甘特图"""
    
    BEHAVIOR_COLORS = {
        '举手':     '#4caf50',
        '阅读':     '#00bcd4',
        '写作':     '#8bc34a',
        '使用手机': '#f44336',
        '低头':     '#ff9800',
        '趴桌':     '#9c27b0',
        # 兼容英文字段
        'Hand Up':   '#4caf50',
        'Reading':   '#00bcd4',
        'Writing':   '#8bc34a',
        'Using Phone':'#f44336',
        'Head Down': '#ff9800',
        'Sleeping':  '#9c27b0',
    }
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._history = []  # [(timestamp, behavior_name)]
        self.setMinimumHeight(60)
    
    def set_data(self, history: list):
        """history: [(timestamp, behavior_name), ...]"""
        self._history = history
        self.update()
    
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        w, h = self.width(), self.height()
        painter.fillRect(self.rect(), QColor('#ffffff'))
        
        if len(self._history) < 2:
            painter.setPen(QColor('#bdc1c6'))
            painter.setFont(QFont('Microsoft YaHei UI', 10))
            painter.drawText(self.rect(), Qt.AlignCenter, '暂无足够记录')
            return
        
        margin_l, margin_r = 8, 8
        margin_t, margin_b = 8, 20
        chart_w = w - margin_l - margin_r
        bar_h = h - margin_t - margin_b
        
        t0 = self._history[0][0]
        t1 = self._history[-1][0]
        total_t = max(t1 - t0, 1e-6)
        
        # 绘制色块
        painter.setPen(Qt.NoPen)
        for i in range(len(self._history) - 1):
            ts, name = self._history[i]
            ts_next = self._history[i + 1][0]
            color = QColor(self.BEHAVIOR_COLORS.get(name, '#cccccc'))
            
            x = margin_l + int(chart_w * (ts - t0) / total_t)
            x_end = margin_l + int(chart_w * (ts_next - t0) / total_t)
            seg_w = max(x_end - x, 2)
            
            painter.setBrush(color)
            painter.drawRoundedRect(x, margin_t, seg_w, bar_h, 3, 3)
        
        # 最后一段（到末尾）
        ts_last, name_last = self._history[-1]
        color = QColor(self.BEHAVIOR_COLORS.get(name_last, '#cccccc'))
        x_last = margin_l + int(chart_w * (ts_last - t0) / total_t)
        if x_last < margin_l + chart_w - 2:
            painter.setBrush(color)
            painter.drawRoundedRect(x_last, margin_t, margin_l + chart_w - x_last, bar_h, 3, 3)
        
        # X 轴时间标注
        painter.setPen(QColor('#5f6368'))
        painter.setFont(QFont('Microsoft YaHei UI', 8))
        painter.drawText(margin_l, h - 4, f'{t0:.0f}s')
        mid_str = f'{(t0+t1)/2:.0f}s'
        mid_x = w // 2 - 15
        painter.drawText(mid_x, h - 4, mid_str)
        painter.drawText(w - margin_r - 35, h - 4, f'{t1:.0f}s')


class StudentBehaviorPanel(QWidget):
    """学生个体行为分析面板
    
    包含：
    - 三个摘要指标小卡片（专注率 / 在线时长 / 状态切换次数）
    - 行为占比水平条形图
    - 行为时间轴甘特图
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(12)
        
        # --- 摘要指标行 ---
        summary_row = QHBoxLayout()
        summary_row.setSpacing(10)
        
        self._card_attention = self._make_mini_card('专注率', '—', '#34a853')
        self._card_duration  = self._make_mini_card('在线时长', '—', '#1a73e8')
        self._card_switches  = self._make_mini_card('状态切换', '—', '#fbbc04')
        
        summary_row.addWidget(self._card_attention)
        summary_row.addWidget(self._card_duration)
        summary_row.addWidget(self._card_switches)
        layout.addLayout(summary_row)
        
        # --- 行为占比条形图 ---
        bar_title = QLabel('📊 行为时长占比')
        bar_title.setStyleSheet('QLabel { font-size: 12px; font-weight: bold; color: #5f6368; border: none; }')
        layout.addWidget(bar_title)
        
        self._bar_chart = BehaviorBarWidget()
        layout.addWidget(self._bar_chart)
        
        # --- 行为时间轴 ---
        timeline_title = QLabel('🕐 行为时间轴')
        timeline_title.setStyleSheet('QLabel { font-size: 12px; font-weight: bold; color: #5f6368; border: none; }')
        layout.addWidget(timeline_title)
        
        self._timeline = BehaviorTimelineWidget()
        layout.addWidget(self._timeline)
    
    def _make_mini_card(self, label: str, value: str, color: str) -> QFrame:
        """创建小型指标卡片"""
        card = QFrame()
        card.setFixedHeight(64)
        card.setStyleSheet(f"""
            QFrame {{
                background: #f8f9fa;
                border: 1px solid #e0e0e0;
                border-left: 3px solid {color};
                border-radius: 6px;
            }}
        """)
        v = QVBoxLayout(card)
        v.setContentsMargins(10, 6, 10, 6)
        v.setSpacing(2)
        
        lbl = QLabel(label)
        lbl.setStyleSheet('QLabel { font-size: 11px; color: #5f6368; border: none; background: transparent; }')
        v.addWidget(lbl)
        
        val = QLabel(value)
        val.setStyleSheet(f'QLabel {{ font-size: 18px; font-weight: bold; color: {color}; border: none; background: transparent; }}')
        v.addWidget(val)
        
        card._val_lbl = val
        return card
    
    def refresh(self, student_stats: dict, behavior_history: list):
        """刷新面板数据
        
        Args:
            student_stats: get_student_statistics() 返回的字典
            behavior_history: [(timestamp, behavior_name), ...] 列表
        """
        if not student_stats:
            return
        
        # -- 摘要指标 --
        attention_pct = student_stats.get('attention_ratio', 0.0) * 100
        total_dur = student_stats.get('total_duration', 0.0)
        switches = student_stats.get('switch_count', 0)
        
        dur_min = int(total_dur) // 60
        dur_sec = int(total_dur) % 60
        dur_str = f'{dur_min}m{dur_sec:02d}s' if dur_min > 0 else f'{dur_sec}s'
        
        self._card_attention._val_lbl.setText(f'{attention_pct:.1f}%')
        self._card_duration._val_lbl.setText(dur_str)
        self._card_switches._val_lbl.setText(str(switches))
        
        # -- 条形图 --
        pct_data = student_stats.get('state_percentages', {})
        # 将英文 key 映射为中文
        name_map = {
            '举手': '举手', '阅读': '阅读', '写作': '写作',
            '使用手机': '使用手机', '低头': '低头', '趴桌': '趴桌',
            'Hand Up': '举手', 'Reading': '阅读', 'Writing': '写作',
            'Using Phone': '使用手机', 'Head Down': '低头', 'Sleeping': '趴桌',
            '专注/听讲': '举手', '走神/东张西望': '低头',
        }
        bar_data = {}
        for raw_name, pct in pct_data.items():
            cn_name = name_map.get(raw_name, raw_name)
            bar_data[cn_name] = bar_data.get(cn_name, 0.0) + pct
        self._bar_chart.set_data(bar_data)
        
        # -- 时间轴 --
        self._timeline.set_data(behavior_history)
