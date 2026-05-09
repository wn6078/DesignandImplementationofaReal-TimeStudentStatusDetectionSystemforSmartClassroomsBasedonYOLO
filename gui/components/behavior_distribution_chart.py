"""
BehaviorDistributionChart组件 - 行为状态分布饼图

使用PyQtGraph实现饼图，显示课堂整体各行为状态的分布比例
固定尺寸400x400px，集成BehaviorConfigManager获取颜色配置
"""

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QPainter, QColor, QPen, QFont, QBrush
import math
from typing import Dict, Optional


class BehaviorDistributionChart(QWidget):
    """行为状态分布饼图组件
    
    显示课堂整体各行为状态的分布比例
    - 固定尺寸：400x400px
    - 显示百分比标注和图例
    - 集成BehaviorConfigManager获取颜色配置
    
    Signals:
        data_point_clicked: 数据点点击信号，参数为状态名称
    """
    
    # 信号定义
    data_point_clicked = pyqtSignal(str)
    
    def __init__(self, behavior_config_manager=None, parent=None):
        """初始化饼图组件
        
        Args:
            behavior_config_manager: 行为配置管理器实例（可选）
            parent: 父组件
        """
        super().__init__(parent)
        self.behavior_config_manager = behavior_config_manager
        self.data: Dict[str, float] = {}  # {state_name: percentage}
        self.total_count = 0
        
        # 设置固定尺寸
        self.setFixedSize(400, 400)
        
        self._init_ui()
    
    def set_behavior_config_manager(self, manager):
        """设置行为配置管理器
        
        Args:
            manager: BehaviorConfigManager实例
        """
        self.behavior_config_manager = manager
        self.update()
    
    def _init_ui(self):
        """初始化界面"""
        # 主布局
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        
        # 标题栏（包含标题和导出按钮）
        header_layout = QHBoxLayout()
        header_layout.setSpacing(10)
        
        # 标题
        title_label = QLabel("课堂整体状态分布")
        title_label.setStyleSheet("""
            font-size: 16px;
            font-weight: 600;
            color: #333333;
            padding: 5px;
        """)
        title_label.setAlignment(Qt.AlignLeft)
        header_layout.addWidget(title_label, 1)
        
        # 导出按钮
        from PyQt5.QtWidgets import QPushButton
        self.export_btn = QPushButton("📥 导出")
        self.export_btn.setStyleSheet("""
            QPushButton {
                background-color: #667eea;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 5px 15px;
                font-size: 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #5568d3;
            }
            QPushButton:pressed {
                background-color: #4451b8;
            }
        """)
        self.export_btn.clicked.connect(self._on_export_clicked)
        header_layout.addWidget(self.export_btn)
        
        layout.addLayout(header_layout)
        
        # 图表容器
        self.chart_frame = QFrame()
        self.chart_frame.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border-radius: 8px;
                border: 1px solid #e0e0e0;
            }
        """)
        layout.addWidget(self.chart_frame, 1)
    
    def update_data(self, data: Dict[str, int]):
        """更新图表数据
        
        Args:
            data: 状态统计数据，格式为 {state_name: count}
        """
        # 计算总数
        self.total_count = sum(data.values())
        
        # 计算百分比
        self.data = {}
        if self.total_count > 0:
            for state_name, count in data.items():
                percentage = (count / self.total_count) * 100
                self.data[state_name] = percentage
        
        # 触发重绘
        self.update()
    
    def paintEvent(self, event):
        """绘制事件"""
        super().paintEvent(event)
        
        if not self.data or self.total_count == 0:
            self._draw_empty_state()
            return
        
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # 计算绘图区域
        chart_rect = self.chart_frame.geometry()
        center_x = chart_rect.center().x()
        center_y = chart_rect.center().y()
        radius = min(chart_rect.width(), chart_rect.height()) // 2 - 60
        
        # 绘制饼图
        start_angle = 0
        for state_name, percentage in self.data.items():
            if percentage <= 0:
                continue
            
            # 获取颜色（零值数据使用灰色）
            if percentage == 0:
                color = QColor('#cccccc')  # 零值使用灰色
            else:
                color = self._get_color_for_state(state_name)
            
            # 检查是否超范围（超过100%，理论上不应该发生，但作为保护）
            is_out_of_range = percentage > 100
            
            # 计算扇形角度（Qt使用1/16度为单位）
            span_angle = int(percentage * 360 / 100 * 16)
            
            # 绘制扇形
            painter.setBrush(QBrush(color))
            
            # 超范围数据使用特殊边框
            if is_out_of_range:
                painter.setPen(QPen(QColor("#ff0000"), 3))  # 红色粗边框
            else:
                painter.setPen(QPen(QColor("#ffffff"), 2))
            
            painter.drawPie(
                center_x - radius,
                center_y - radius,
                radius * 2,
                radius * 2,
                start_angle,
                span_angle
            )
            
            # 绘制百分比标注
            if percentage >= 5:  # 只显示占比大于5%的标注
                self._draw_percentage_label(
                    painter,
                    center_x,
                    center_y,
                    radius,
                    start_angle + span_angle // 2,
                    f"{percentage:.1f}%",
                    is_out_of_range
                )
            
            start_angle += span_angle
        
        # 绘制图例
        self._draw_legend(painter)
    
    def _draw_empty_state(self):
        """绘制空状态"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # 绘制提示文字
        font = QFont("Microsoft YaHei", 14)
        painter.setFont(font)
        painter.setPen(QColor("#999999"))
        
        text = "暂无数据"
        rect = self.chart_frame.geometry()
        painter.drawText(rect, Qt.AlignCenter, text)
    
    def _draw_percentage_label(self, painter, center_x, center_y, radius, angle, text, is_out_of_range=False):
        """绘制百分比标注
        
        Args:
            painter: QPainter对象
            center_x: 圆心X坐标
            center_y: 圆心Y坐标
            radius: 半径
            angle: 角度（1/16度单位）
            text: 标注文字
            is_out_of_range: 是否为超范围数据
        """
        # 转换角度为弧度
        angle_rad = (angle / 16) * math.pi / 180
        
        # 计算标注位置（在半径的2/3处）
        label_radius = radius * 0.65
        label_x = center_x + label_radius * math.cos(angle_rad)
        label_y = center_y - label_radius * math.sin(angle_rad)
        
        # 绘制文字
        font = QFont("Microsoft YaHei", 11, QFont.Bold)
        painter.setFont(font)
        
        # 超范围数据使用红色文字
        if is_out_of_range:
            painter.setPen(QColor("#ff0000"))
        else:
            painter.setPen(QColor("#ffffff"))
        
        # 计算文字边界
        fm = painter.fontMetrics()
        text_width = fm.width(text)
        text_height = fm.height()
        
        # 绘制文字（居中）
        painter.drawText(
            int(label_x - text_width / 2),
            int(label_y + text_height / 4),
            text
        )
    
    def _draw_legend(self, painter):
        """绘制图例
        
        Args:
            painter: QPainter对象
        """
        if not self.data:
            return
        
        # 图例位置（右下角）
        legend_x = self.width() - 150
        legend_y = self.height() - 30 - len(self.data) * 25
        
        # 绘制图例背景
        painter.setBrush(QBrush(QColor(255, 255, 255, 230)))
        painter.setPen(QPen(QColor("#e0e0e0"), 1))
        painter.drawRoundedRect(
            legend_x - 10,
            legend_y - 10,
            140,
            len(self.data) * 25 + 20,
            5,
            5
        )
        
        # 绘制图例项
        font = QFont("Microsoft YaHei", 10)
        painter.setFont(font)
        
        y_offset = 0
        for state_name, percentage in self.data.items():
            # 获取颜色（零值使用灰色）
            if percentage == 0:
                color = QColor('#cccccc')
            else:
                color = self._get_color_for_state(state_name)
            
            # 绘制颜色方块
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.NoPen)
            painter.drawRect(legend_x, legend_y + y_offset, 15, 15)
            
            # 绘制文字（零值使用灰色文字）
            display_name = self._get_display_name(state_name)
            if percentage == 0:
                painter.setPen(QColor("#999999"))  # 零值使用灰色文字
                text = f"{display_name} (0.0%)"
            else:
                painter.setPen(QColor("#333333"))
                text = f"{display_name} ({percentage:.1f}%)"
            
            painter.drawText(
                legend_x + 20,
                legend_y + y_offset + 12,
                text
            )
            
            y_offset += 25
    
    def _get_color_for_state(self, state_name: str) -> QColor:
        """获取状态颜色
        
        从BehaviorConfigManager获取颜色，确保颜色编码一致性。
        如果没有配置管理器或状态不存在，返回灰色。
        
        Args:
            state_name: 状态名称
            
        Returns:
            QColor对象
        """
        if self.behavior_config_manager:
            color_hex = self.behavior_config_manager.get_color_for_state(state_name)
            if color_hex:
                return QColor(color_hex)
        
        # 如果没有配置管理器或状态不存在，返回灰色（用于零值数据）
        return QColor('#cccccc')
    
    def _get_display_name(self, state_name: str) -> str:
        """获取状态显示名称
        
        从BehaviorConfigManager获取显示名称，确保命名一致性。
        如果没有配置管理器或状态不存在，返回原名称。
        
        Args:
            state_name: 状态名称
            
        Returns:
            显示名称
        """
        if self.behavior_config_manager:
            return self.behavior_config_manager.get_display_name(state_name)
        
        # 如果没有配置管理器，返回原名称
        return state_name
    
    def mousePressEvent(self, event):
        """鼠标点击事件"""
        if event.button() == Qt.LeftButton:
            # 计算点击位置对应的状态
            state_name = self._get_state_at_position(event.pos())
            if state_name:
                self.data_point_clicked.emit(state_name)
        
        super().mousePressEvent(event)
    
    def _get_state_at_position(self, pos) -> Optional[str]:
        """获取指定位置对应的状态
        
        Args:
            pos: 鼠标位置
            
        Returns:
            状态名称，如果不在饼图区域则返回None
        """
        if not self.data:
            return None
        
        # 计算点击位置相对于圆心的角度
        chart_rect = self.chart_frame.geometry()
        center_x = chart_rect.center().x()
        center_y = chart_rect.center().y()
        
        dx = pos.x() - center_x
        dy = center_y - pos.y()  # Y轴向下为正
        
        # 计算距离
        distance = math.sqrt(dx * dx + dy * dy)
        radius = min(chart_rect.width(), chart_rect.height()) // 2 - 60
        
        # 检查是否在饼图区域内
        if distance > radius:
            return None
        
        # 计算角度（0-360度）
        angle = math.atan2(dy, dx) * 180 / math.pi
        if angle < 0:
            angle += 360
        
        # 查找对应的状态
        start_angle = 0
        for state_name, percentage in self.data.items():
            span_angle = percentage * 360 / 100
            if start_angle <= angle < start_angle + span_angle:
                return state_name
            start_angle += span_angle
        
        return None
    
    def export_chart(self, file_path: str, format: str = 'PNG') -> bool:
        """导出图表
        
        Args:
            file_path: 导出文件路径
            format: 导出格式（'PNG' 或 'SVG'）
            
        Returns:
            导出是否成功
        """
        try:
            if format.upper() == 'PNG':
                pixmap = self.grab()
                return pixmap.save(file_path, 'PNG')
            elif format.upper() == 'SVG':
                # SVG导出需要额外的库支持
                from PyQt5.QtSvg import QSvgGenerator
                generator = QSvgGenerator()
                generator.setFileName(file_path)
                generator.setSize(self.size())
                generator.setViewBox(self.rect())
                
                painter = QPainter()
                painter.begin(generator)
                self.render(painter)
                painter.end()
                return True
            else:
                return False
        except Exception as e:
            print(f"导出图表失败: {str(e)}")
            return False
    
    def _on_export_clicked(self):
        """导出按钮点击事件"""
        from PyQt5.QtWidgets import QFileDialog, QMessageBox
        from datetime import datetime
        
        # 生成默认文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_filename = f"behavior_distribution_{timestamp}.png"
        
        # 打开文件保存对话框
        file_path, selected_filter = QFileDialog.getSaveFileName(
            self,
            "导出图表",
            default_filename,
            "PNG图片 (*.png);;SVG矢量图 (*.svg)"
        )
        
        if file_path:
            # 根据选择的过滤器确定格式
            if selected_filter.startswith("SVG"):
                format = 'SVG'
                if not file_path.endswith('.svg'):
                    file_path += '.svg'
            else:
                format = 'PNG'
                if not file_path.endswith('.png'):
                    file_path += '.png'
            
            # 导出图表
            success = self.export_chart(file_path, format)
            
            if success:
                QMessageBox.information(
                    self,
                    "导出成功",
                    f"图表已成功导出到：\n{file_path}"
                )
            else:
                QMessageBox.warning(
                    self,
                    "导出失败",
                    "图表导出失败，请检查文件路径和权限。"
                )
