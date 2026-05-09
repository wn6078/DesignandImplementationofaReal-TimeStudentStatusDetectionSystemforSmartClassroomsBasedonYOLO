"""
ChartManager - 图表管理器

管理DashboardPage的图表绘制和更新，支持饼图和折线图。
使用PyQtGraph库实现高性能图表渲染。
"""

import logging
from typing import Dict, List, Optional
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt5.QtCore import Qt, QRectF, QPointF, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen, QBrush, QFont, QPainterPath
import pyqtgraph as pg
import math

logger = logging.getLogger(__name__)


class PieChartWidget(QWidget):
    """自定义饼图组件
    
    由于PyQtGraph不直接支持饼图，使用QPainter自定义绘制。
    支持鼠标悬停显示数值和主题切换。
    """
    
    def __init__(self, parent: Optional[QWidget] = None):
        """初始化饼图组件"""
        super().__init__(parent)
        self._data: Dict[str, int] = {}
        self._colors: Dict[str, str] = {}
        self._theme = "dark"
        self._hover_index = -1
        self.setMinimumSize(300, 300)
        self.setMouseTracking(True)
        
    def set_data(self, data: Dict[str, int], colors: Dict[str, str]):
        """设置饼图数据
        
        Args:
            data: 行为统计数据
            colors: 颜色映射
        """
        self._data = data
        self._colors = colors
        self.update()
        
    def set_theme(self, theme: str):
        """设置主题
        
        Args:
            theme: 'dark' | 'light'
        """
        self._theme = theme
        self.update()
        
    def paintEvent(self, event):
        """绘制饼图"""
        if not self._data:
            return
            
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # 计算总数和百分比
        total = sum(self._data.values())
        if total == 0:
            return
            
        # 计算饼图区域
        width = self.width()
        height = self.height()
        size = min(width, height) - 100  # 留出空间显示标签
        rect = QRectF((width - size) / 2, (height - size) / 2, size, size)
        
        # 绘制饼图扇形
        start_angle = 0
        behaviors = list(self._data.keys())
        
        for i, (behavior, value) in enumerate(self._data.items()):
            percentage = value / total
            span_angle = int(percentage * 360 * 16)  # Qt使用1/16度
            
            # 获取颜色
            color = QColor(self._colors.get(behavior, '#6b7280'))
            
            # 如果鼠标悬停，增加亮度
            if i == self._hover_index:
                color = color.lighter(120)
            
            # 绘制扇形
            painter.setBrush(QBrush(color))
            painter.setPen(QPen(QColor('#1c1c1e' if self._theme == 'dark' else '#ffffff'), 2))
            painter.drawPie(rect, start_angle, span_angle)
            
            # 计算标签位置（在扇形中间）
            mid_angle = (start_angle + span_angle / 2) / 16 / 180 * math.pi
            label_radius = size / 2 + 30
            label_x = width / 2 + label_radius * math.cos(mid_angle)
            label_y = height / 2 - label_radius * math.sin(mid_angle)
            
            # 绘制标签
            text_color = QColor('#ffffff' if self._theme == 'dark' else '#1c1c1e')
            painter.setPen(QPen(text_color))
            painter.setFont(QFont('Arial', 10))
            
            label_text = f"{behavior}\n{percentage*100:.1f}%"
            text_rect = QRectF(label_x - 40, label_y - 20, 80, 40)
            painter.drawText(text_rect, Qt.AlignCenter, label_text)
            
            start_angle += span_angle
            
    def mouseMoveEvent(self, event):
        """鼠标移动事件 - 检测悬停"""
        if not self._data:
            return
            
        # 计算鼠标相对于圆心的位置
        width = self.width()
        height = self.height()
        center_x = width / 2
        center_y = height / 2
        
        dx = event.x() - center_x
        dy = center_y - event.y()  # Y轴反向
        
        # 计算角度
        angle = math.atan2(dy, dx)
        if angle < 0:
            angle += 2 * math.pi
        angle_deg = angle * 180 / math.pi
        
        # 计算距离
        distance = math.sqrt(dx * dx + dy * dy)
        size = min(width, height) - 100
        radius = size / 2
        
        # 检查是否在饼图内
        if distance > radius:
            if self._hover_index != -1:
                self._hover_index = -1
                self.update()
            return
        
        # 找到对应的扇形
        total = sum(self._data.values())
        start_angle = 0
        
        for i, value in enumerate(self._data.values()):
            percentage = value / total
            span_angle = percentage * 360
            
            if start_angle <= angle_deg < start_angle + span_angle:
                if self._hover_index != i:
                    self._hover_index = i
                    self.update()
                return
                
            start_angle += span_angle
            
        if self._hover_index != -1:
            self._hover_index = -1
            self.update()


class ChartManager:
    """图表管理器
    
    管理DashboardPage的图表绘制和更新。
    支持饼图（行为分布）和折线图（专注率趋势）。
    支持深色/浅色主题切换。
    """
    
    def __init__(self, parent_widget: Optional[QWidget] = None):
        """初始化图表管理器
        
        Args:
            parent_widget: 父组件（用于放置图表）
        """
        self._parent = parent_widget
        self._pie_chart: Optional[QWidget] = None
        self._line_chart: Optional[pg.PlotWidget] = None
        self._line_chart_data: Dict[str, List] = {'timestamps': [], 'values': []}
        self._current_theme = "dark"
        
        # 行为颜色映射（与设计文档一致）
        self._behavior_colors = {
            '专注': '#10b981',    # 绿色
            '低头': '#f59e0b',    # 橙色
            '使用手机': '#ef4444', # 红色
            '睡觉': '#8b5cf6',    # 紫色
            '其他': '#6b7280'     # 灰色
        }
        
        logger.info("ChartManager初始化完成")
    
    def create_pie_chart(self, container: QWidget) -> QWidget:
        """创建饼图
        
        Args:
            container: 容器组件
            
        Returns:
            饼图组件
        """
        logger.debug("创建饼图组件")
        
        # 创建自定义饼图组件
        pie_widget = PieChartWidget(container)
        pie_widget.set_theme(self._current_theme)
        
        self._pie_chart = pie_widget
        
        logger.info("饼图组件创建完成")
        return pie_widget
    
    def create_line_chart(self, container: QWidget) -> pg.PlotWidget:
        """创建折线图
        
        Args:
            container: 容器组件
            
        Returns:
            PyQtGraph图表组件
        """
        logger.debug("创建折线图组件")
        
        # 创建PlotWidget
        plot = pg.PlotWidget(container)
        
        # 设置背景颜色（深色主题）
        plot.setBackground('#1c1c1e')
        
        # 显示网格
        plot.showGrid(x=True, y=True, alpha=0.3)
        
        # 设置标签
        plot.setLabel('left', '专注率 (%)')
        plot.setLabel('bottom', '时间')
        
        # 设置Y轴范围
        plot.setYRange(0, 100)
        
        # 设置样式
        plot.getAxis('left').setPen(pg.mkPen('#a1a1a6', width=1))
        plot.getAxis('bottom').setPen(pg.mkPen('#a1a1a6', width=1))
        plot.getAxis('left').setTextPen('#a1a1a6')
        plot.getAxis('bottom').setTextPen('#a1a1a6')
        
        # 启用鼠标交互
        plot.setMouseEnabled(x=True, y=False)
        
        self._line_chart = plot
        self._line_chart_data = {'timestamps': [], 'values': []}  # 存储数据用于悬停显示
        
        logger.info("折线图组件创建完成")
        return plot
    
    def update_pie_chart(self, data: Dict[str, int]):
        """更新饼图数据
        
        Args:
            data: 行为统计数据，格式为 {'专注': 45, '低头': 20, ...}
        """
        if not self._pie_chart:
            logger.warning("饼图组件未创建，无法更新数据")
            return
        
        logger.debug(f"更新饼图数据: {data}")
        
        # 更新饼图数据
        if isinstance(self._pie_chart, PieChartWidget):
            self._pie_chart.set_data(data, self._behavior_colors)
        
        logger.info("饼图数据更新完成")
    
    def update_line_chart(self, timestamps: List[str], values: List[float]):
        """更新折线图数据
        
        Args:
            timestamps: 时间戳列表，如 ['09:00', '09:30', '10:00']
            values: 数值列表，如 [75.5, 78.2, 82.1]
        """
        if not self._line_chart:
            logger.warning("折线图组件未创建，无法更新数据")
            return
        
        if len(timestamps) != len(values):
            logger.error(f"时间戳和数值列表长度不匹配: {len(timestamps)} vs {len(values)}")
            return
        
        logger.debug(f"更新折线图数据: {len(timestamps)}个数据点")
        
        # 存储数据用于悬停显示
        self._line_chart_data = {'timestamps': timestamps, 'values': values}
        
        # 清除旧数据
        self._line_chart.clear()
        
        # 绘制平滑曲线
        x = list(range(len(timestamps)))
        pen = pg.mkPen('#6366f1', width=2)
        
        # 使用connect='finite'实现平滑曲线效果
        curve = self._line_chart.plot(
            x, values, 
            pen=pen, 
            symbol='o', 
            symbolSize=8, 
            symbolBrush='#6366f1',
            symbolPen=pg.mkPen('#6366f1', width=2),
            connect='finite'  # 平滑连接
        )
        
        # 设置X轴标签
        axis = self._line_chart.getAxis('bottom')
        ticks = [[(i, timestamps[i]) for i in range(len(timestamps))]]
        axis.setTicks(ticks)
        
        # 添加鼠标悬停显示数值的功能
        self._setup_hover_tooltip()
        
        logger.info("折线图数据更新完成")
    
    def _setup_hover_tooltip(self):
        """设置鼠标悬停显示数值的功能"""
        if not self._line_chart:
            return
        
        # 创建文本标签用于显示悬停信息
        text_item = pg.TextItem(anchor=(0.5, 1.0))
        text_item.setVisible(False)
        self._line_chart.addItem(text_item)
        
        # 创建垂直线用于指示位置
        vline = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen('#6366f1', width=1, style=Qt.DashLine))
        vline.setVisible(False)
        self._line_chart.addItem(vline)
        
        # 存储引用
        self._hover_text = text_item
        self._hover_vline = vline
        
        # 连接鼠标移动事件
        def on_mouse_moved(pos):
            if not self._line_chart_data['timestamps']:
                return
            
            # 获取鼠标在图表坐标系中的位置
            mouse_point = self._line_chart.plotItem.vb.mapSceneToView(pos)
            x_pos = mouse_point.x()
            
            # 找到最近的数据点
            if 0 <= x_pos < len(self._line_chart_data['timestamps']):
                index = int(round(x_pos))
                if 0 <= index < len(self._line_chart_data['timestamps']):
                    timestamp = self._line_chart_data['timestamps'][index]
                    value = self._line_chart_data['values'][index]
                    
                    # 显示文本
                    text_item.setText(f"{timestamp}\n{value:.1f}%")
                    text_item.setPos(index, value)
                    text_item.setVisible(True)
                    
                    # 显示垂直线
                    vline.setPos(index)
                    vline.setVisible(True)
                else:
                    text_item.setVisible(False)
                    vline.setVisible(False)
            else:
                text_item.setVisible(False)
                vline.setVisible(False)
        
        # 连接信号
        proxy = pg.SignalProxy(
            self._line_chart.scene().sigMouseMoved, 
            rateLimit=60, 
            slot=on_mouse_moved
        )
        self._hover_proxy = proxy  # 保持引用防止被垃圾回收
    
    def apply_theme(self, theme: str):
        """应用主题到图表
        
        Args:
            theme: 'dark' | 'light'
        """
        self._current_theme = theme
        logger.debug(f"应用主题: {theme}")
        
        # 应用主题到饼图
        if self._pie_chart and isinstance(self._pie_chart, PieChartWidget):
            self._pie_chart.set_theme(theme)
        
        # 应用主题到折线图
        if not self._line_chart:
            logger.warning("折线图组件未创建，无法应用主题")
            return
        
        if theme == "dark":
            # 深色主题
            self._line_chart.setBackground('#1c1c1e')
            self._line_chart.getAxis('left').setPen(pg.mkPen('#a1a1a6', width=1))
            self._line_chart.getAxis('bottom').setPen(pg.mkPen('#a1a1a6', width=1))
            self._line_chart.getAxis('left').setTextPen('#a1a1a6')
            self._line_chart.getAxis('bottom').setTextPen('#a1a1a6')
        else:
            # 浅色主题
            self._line_chart.setBackground('#ffffff')
            self._line_chart.getAxis('left').setPen(pg.mkPen('#1c1c1e', width=1))
            self._line_chart.getAxis('bottom').setPen(pg.mkPen('#1c1c1e', width=1))
            self._line_chart.getAxis('left').setTextPen('#1c1c1e')
            self._line_chart.getAxis('bottom').setTextPen('#1c1c1e')
        
        logger.info(f"主题应用完成: {theme}")
    
    def get_behavior_color(self, behavior: str) -> str:
        """获取行为对应的颜色
        
        Args:
            behavior: 行为名称
            
        Returns:
            颜色十六进制字符串
        """
        return self._behavior_colors.get(behavior, '#6b7280')
