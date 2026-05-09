"""
BehaviorChangeLineChart组件 - 学生行为变化折线图

使用PyQtGraph实现折线图，显示选定学生的行为状态随时间变化的轨迹
支持工具提示、空状态提示等功能
"""

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
import pyqtgraph as pg
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass


@dataclass
class BehaviorChangePoint:
    """行为变化数据点
    
    Attributes:
        timestamp: 时间戳
        behavior_state: 行为状态名称
        duration: 持续时长（秒）
    """
    timestamp: float
    behavior_state: str
    duration: float = 0.0
    
    def get_datetime(self) -> datetime:
        """获取datetime对象"""
        return datetime.fromtimestamp(self.timestamp)
    
    def get_time_str(self) -> str:
        """获取时间字符串"""
        return self.get_datetime().strftime("%H:%M:%S")


class BehaviorChangeLineChart(QWidget):
    """学生行为变化折线图组件
    
    显示选定学生的行为状态随时间变化的轨迹
    - 尺寸：全宽 x 300-400px
    - X轴：时间
    - Y轴：行为状态（离散值）
    - 支持工具提示（悬停显示详细信息）
    - 支持空状态提示
    
    Signals:
        data_point_clicked: 数据点点击信号，参数为数据点信息字典
    """
    
    # 信号定义
    data_point_clicked = pyqtSignal(dict)
    
    def __init__(self, behavior_config_manager=None, parent=None):
        """初始化折线图组件
        
        Args:
            behavior_config_manager: 行为配置管理器实例（可选）
            parent: 父组件
        """
        super().__init__(parent)
        self.behavior_config_manager = behavior_config_manager
        self.student_id: Optional[int] = None
        self.data_points: List[BehaviorChangePoint] = []
        self.state_mapping: Dict[str, int] = {}  # 状态名称到Y轴值的映射
        
        # 设置尺寸约束
        self.setMinimumHeight(300)
        self.setMaximumHeight(400)
        
        self._init_ui()
    
    def set_behavior_config_manager(self, manager):
        """设置行为配置管理器
        
        Args:
            manager: BehaviorConfigManager实例
        """
        self.behavior_config_manager = manager
        self._update_state_mapping()
        self._update_chart()
    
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
        title_label = QLabel("学生行为变化轨迹")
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
        self.export_btn.setEnabled(False)  # 初始禁用，有数据时启用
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
        
        chart_layout = QVBoxLayout(self.chart_frame)
        chart_layout.setContentsMargins(5, 5, 5, 5)
        
        # 创建PyQtGraph图表
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground('#ffffff')
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        
        # 设置标签
        self.plot_widget.setLabel('bottom', '时间')
        self.plot_widget.setLabel('left', '行为状态')
        
        # 设置Y轴刻度（将在有数据时更新）
        self.plot_widget.getAxis('left').setTicks([])
        
        chart_layout.addWidget(self.plot_widget)
        
        # 空状态标签
        self.empty_label = QLabel("请选择学生以查看行为变化轨迹")
        self.empty_label.setStyleSheet("""
            font-size: 14px;
            color: #999999;
            padding: 50px;
        """)
        self.empty_label.setAlignment(Qt.AlignCenter)
        chart_layout.addWidget(self.empty_label)
        
        layout.addWidget(self.chart_frame, 1)
        
        # 初始显示空状态
        self.plot_widget.hide()
        self.empty_label.show()
    
    def _update_state_mapping(self):
        """更新状态映射"""
        self.state_mapping.clear()
        
        if self.behavior_config_manager:
            states = self.behavior_config_manager.get_enabled_states()
            for i, state in enumerate(states):
                self.state_mapping[state.name] = i
        else:
            # 默认状态映射
            default_states = ['FOCUSED', 'DISTRACTED', 'HEAD_DOWN', 'HAND_UP', 'USING_DEVICE', 'SLEEPING']
            for i, state in enumerate(default_states):
                self.state_mapping[state] = i
    
    def update_student_data(self, student_id: int, data: List[Dict]):
        """更新学生数据
        
        Args:
            student_id: 学生ID
            data: 行为变化数据列表，每项包含：
                - timestamp: 时间戳
                - behavior_state: 行为状态名称
                - duration: 持续时长（可选）
        """
        self.student_id = student_id
        
        # 转换数据
        self.data_points = []
        for item in data:
            point = BehaviorChangePoint(
                timestamp=item['timestamp'],
                behavior_state=item['behavior_state'],
                duration=item.get('duration', 0.0)
            )
            self.data_points.append(point)
        
        # 按时间排序
        self.data_points.sort(key=lambda p: p.timestamp)
        
        # 启用或禁用导出按钮
        self.export_btn.setEnabled(len(self.data_points) > 0)
        
        # 更新图表
        self._update_chart()
    
    def _update_chart(self):
        """更新图表"""
        # 清空图表
        self.plot_widget.clear()
        
        if not self.data_points:
            # 显示空状态
            self.plot_widget.hide()
            self.empty_label.show()
            if self.student_id is not None:
                self.empty_label.setText(f"学生 {self.student_id} 暂无行为变化数据")
            else:
                self.empty_label.setText("请选择学生以查看行为变化轨迹")
            return
        
        # 隐藏空状态标签
        self.empty_label.hide()
        self.plot_widget.show()
        
        # 更新状态映射
        if not self.state_mapping:
            self._update_state_mapping()
        
        # 准备数据
        x_data = []  # 时间（相对于第一个数据点的秒数）
        y_data = []  # 状态值
        colors = []  # 颜色
        symbols = []  # 符号（用于标记特殊数据点）
        
        start_time = self.data_points[0].timestamp
        
        # 检测异常数据点
        max_expected_state_value = len(self.state_mapping) - 1
        
        for point in self.data_points:
            relative_time = point.timestamp - start_time
            state_value = self.state_mapping.get(point.behavior_state, 0)
            
            x_data.append(relative_time)
            y_data.append(state_value)
            
            # 检查是否为超范围数据（状态值超出预期范围）
            is_out_of_range = state_value > max_expected_state_value or state_value < 0
            
            # 获取颜色
            if is_out_of_range:
                # 超范围数据使用红色
                color = QColor('#ff0000')
                symbol = 'x'  # 使用X符号标记
            else:
                color = self._get_color_for_state(point.behavior_state)
                symbol = 'o'  # 正常数据使用圆形
            
            colors.append(color)
            symbols.append(symbol)
        
        # 绘制折线（使用虚线连接零值数据点）
        pen = pg.mkPen(color='#667eea', width=2)
        
        # 分段绘制，零值数据使用虚线
        current_segment_x = []
        current_segment_y = []
        
        for i, (x, y) in enumerate(zip(x_data, y_data)):
            current_segment_x.append(x)
            current_segment_y.append(y)
            
            # 如果是最后一个点或下一个点的状态值为0，绘制当前段
            if i == len(x_data) - 1 or y_data[i + 1] == 0:
                if len(current_segment_x) > 1:
                    # 检查是否包含零值
                    has_zero = any(val == 0 for val in current_segment_y)
                    if has_zero:
                        pen_style = pg.mkPen(color='#cccccc', width=2, style=Qt.DashLine)
                    else:
                        pen_style = pen
                    
                    self.plot_widget.plot(
                        current_segment_x, 
                        current_segment_y, 
                        pen=pen_style
                    )
                
                # 重置段
                if i < len(x_data) - 1:
                    current_segment_x = [x]
                    current_segment_y = [y]
                else:
                    current_segment_x = []
                    current_segment_y = []
        
        # 绘制数据点（使用不同符号和颜色）
        for i, (x, y, color, symbol) in enumerate(zip(x_data, y_data, colors, symbols)):
            # 零值数据使用灰色
            if y == 0:
                color = QColor('#cccccc')
            
            self.plot_widget.plot(
                [x], [y], 
                pen=None, 
                symbol=symbol, 
                symbolSize=8 if symbol == 'o' else 10,
                symbolBrush=color, 
                symbolPen='w'
            )
        
        # 设置Y轴刻度
        self._update_y_axis_ticks()
        
        # 设置X轴格式（显示时间）
        self._setup_x_axis_format(start_time)
        
        # 启用鼠标交互
        self.plot_widget.scene().sigMouseMoved.connect(self._on_mouse_moved)
    
    def _update_y_axis_ticks(self):
        """更新Y轴刻度"""
        if not self.state_mapping:
            return
        
        # 创建刻度列表
        ticks = []
        for state_name, value in sorted(self.state_mapping.items(), key=lambda x: x[1]):
            display_name = self._get_display_name(state_name)
            ticks.append((value, display_name))
        
        # 设置Y轴刻度
        axis = self.plot_widget.getAxis('left')
        axis.setTicks([ticks])
    
    def _setup_x_axis_format(self, start_time: float):
        """设置X轴格式
        
        Args:
            start_time: 起始时间戳
        """
        # 创建自定义时间轴
        axis = self.plot_widget.getAxis('bottom')
        
        # 定义时间格式化函数
        def format_time(value, pos):
            timestamp = start_time + value
            dt = datetime.fromtimestamp(timestamp)
            return dt.strftime("%H:%M:%S")
        
        # 注意：PyQtGraph的AxisItem不直接支持自定义格式化函数
        # 这里我们使用默认的数值显示，表示相对秒数
        # 如果需要更复杂的时间格式，可以考虑使用DateAxisItem
    
    def _on_mouse_moved(self, pos):
        """鼠标移动事件（用于工具提示）
        
        Args:
            pos: 鼠标位置
        """
        # 将场景坐标转换为数据坐标
        mouse_point = self.plot_widget.plotItem.vb.mapSceneToView(pos)
        x = mouse_point.x()
        y = mouse_point.y()
        
        # 查找最近的数据点
        nearest_point = self._find_nearest_point(x, y)
        
        if nearest_point:
            # 显示工具提示
            self._show_tooltip(nearest_point)
    
    def _find_nearest_point(self, x: float, y: float) -> Optional[BehaviorChangePoint]:
        """查找最近的数据点
        
        Args:
            x: X坐标（相对时间）
            y: Y坐标（状态值）
            
        Returns:
            最近的数据点，如果没有则返回None
        """
        if not self.data_points:
            return None
        
        start_time = self.data_points[0].timestamp
        min_distance = float('inf')
        nearest_point = None
        
        for point in self.data_points:
            relative_time = point.timestamp - start_time
            state_value = self.state_mapping.get(point.behavior_state, 0)
            
            # 计算距离（考虑X和Y的不同尺度）
            dx = (relative_time - x) / 60  # 归一化到分钟
            dy = state_value - y
            distance = dx * dx + dy * dy
            
            if distance < min_distance and distance < 1.0:  # 阈值
                min_distance = distance
                nearest_point = point
        
        return nearest_point
    
    def _show_tooltip(self, point: BehaviorChangePoint):
        """显示工具提示
        
        Args:
            point: 数据点
        """
        # 创建工具提示文本
        display_name = self._get_display_name(point.behavior_state)
        time_str = point.get_time_str()
        duration_str = f"{point.duration:.1f}秒" if point.duration > 0 else "未知"
        
        tooltip_text = f"""
        <div style="background-color: rgba(255, 255, 255, 0.95); 
                    padding: 10px; 
                    border: 1px solid #cccccc; 
                    border-radius: 5px;">
            <b>时间：</b>{time_str}<br>
            <b>状态：</b>{display_name}<br>
            <b>持续：</b>{duration_str}
        </div>
        """
        
        # 使用PyQtGraph的TextItem显示工具提示
        # 注意：这里简化处理，实际应用中可能需要更复杂的工具提示实现
        # 可以考虑使用QToolTip或自定义浮动窗口
    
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
    
    def clear_chart(self):
        """清空图表"""
        self.student_id = None
        self.data_points.clear()
        self.plot_widget.clear()
        self.plot_widget.hide()
        self.empty_label.setText("请选择学生以查看行为变化轨迹")
        self.empty_label.show()
        self.export_btn.setEnabled(False)  # 禁用导出按钮
    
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
                exporter = pg.exporters.ImageExporter(self.plot_widget.plotItem)
                exporter.export(file_path)
                return True
            elif format.upper() == 'SVG':
                exporter = pg.exporters.SVGExporter(self.plot_widget.plotItem)
                exporter.export(file_path)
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
        student_suffix = f"_student{self.student_id}" if self.student_id else ""
        default_filename = f"behavior_change{student_suffix}_{timestamp}.png"
        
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
