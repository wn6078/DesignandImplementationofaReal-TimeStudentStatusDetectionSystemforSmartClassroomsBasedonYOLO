# -*- coding: utf-8 -*-
"""
可视化模块 - PyQtGraph版本

提供视频帧绘制和统计图表生成功能，使用PyQtGraph实现高性能渲染。

需求 5.1: 使用PyQtGraph替代matplotlib进行图表渲染
需求 5.2: 支持实时数据更新而不重绘整个图表
需求 5.3: 实现图表的增量更新机制
需求 5.4: 支持大数据量的高效可视化
"""

import cv2
import numpy as np
from typing import List, Tuple, Dict, Any, Optional
from pathlib import Path
import pyqtgraph as pg
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QApplication
import sys

from core.behavior_state import BehaviorState
from core.track_result import TrackResult
from business.student_track_data import StudentTrackData


class VisualizationModulePyQtGraph:
    """
    可视化模块 - PyQtGraph版本
    
    负责在视频帧上绘制检测结果，并生成统计图表。
    使用PyQtGraph实现高性能图表渲染。
    """
    
    def __init__(self):
        """初始化可视化模块，设置颜色映射和绘制参数"""
        # 使用BehaviorState.get_color()获取颜色，确保与GUI组件颜色一致
        # 注意：OpenCV使用BGR格式，需要从RGB转换
        self.color_map = {}
        for state in BehaviorState.get_all_states():
            rgb = BehaviorState.get_color(state)
            # 转换RGB到BGR（OpenCV格式）
            bgr = (rgb[2], rgb[1], rgb[0])
            self.color_map[state] = bgr
        
        # 绘制参数
        self.font_scale = 0.6
        self.thickness = 2
        self.font = cv2.FONT_HERSHEY_SIMPLEX
        
        # 确保QApplication存在（PyQtGraph需要）
        if not QApplication.instance():
            self.app = QApplication(sys.argv)
        else:
            self.app = QApplication.instance()
    
    def draw_bbox(self, frame: np.ndarray, bbox: List[float], 
                  label: str, color: Tuple[int, int, int]) -> np.ndarray:
        """
        绘制单个边界框
        
        Args:
            frame: 输入帧
            bbox: 边界框坐标 [x1, y1, x2, y2]
            label: 标签文本
            color: RGB颜色元组
            
        Returns:
            绘制后的帧
        """
        # 转换坐标为整数
        x1, y1, x2, y2 = map(int, bbox)
        
        # 绘制矩形框
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, self.thickness)
        
        # 准备标签背景
        label_size, baseline = cv2.getTextSize(label, self.font, self.font_scale, self.thickness)
        label_y = max(y1, label_size[1] + 10)
        
        # 绘制标签背景矩形
        cv2.rectangle(frame, 
                     (x1, label_y - label_size[1] - 10),
                     (x1 + label_size[0], label_y + baseline - 10),
                     color, 
                     cv2.FILLED)
        
        # 绘制标签文本（白色）
        cv2.putText(frame, label, (x1, label_y - 7), 
                   self.font, self.font_scale, (255, 255, 255), self.thickness)
        
        return frame
    
    def draw_detections(self, frame: np.ndarray, 
                       tracks: List[TrackResult]) -> np.ndarray:
        """
        在帧上绘制检测结果
        
        Args:
            frame: 输入帧
            tracks: 跟踪结果列表
            
        Returns:
            绘制后的帧
        """
        # 复制帧以避免修改原始数据
        output_frame = frame.copy()
        
        # 遍历所有跟踪结果
        for track in tracks:
            # 获取颜色
            color = self.color_map.get(track.behavior_state, (255, 255, 255))
            
            # 构建标签
            state_name = BehaviorState.get_name(track.behavior_state.value)
            label = f"ID:{track.track_id} {state_name} {track.confidence:.2f}"
            
            # 绘制边界框
            output_frame = self.draw_bbox(output_frame, track.bbox, label, color)
        
        return output_frame
    
    def create_attention_chart(self, history_data: List[Tuple[float, float]]) -> pg.PlotWidget:
        """
        创建专注率折线图（PyQtGraph版本）
        
        需求 5.1: 使用PyQtGraph替代matplotlib进行图表渲染
        需求 5.4: 支持大数据量的高效可视化
        
        Args:
            history_data: 专注率历史数据列表，每个元素为 (时间戳, 专注率)
            
        Returns:
            PyQtGraph PlotWidget对象
        """
        # 创建图表
        plot_widget = pg.PlotWidget()
        plot_widget.setBackground('w')
        plot_widget.setTitle('班级专注率变化趋势', size='14pt')
        plot_widget.setLabel('left', '专注率')
        plot_widget.setLabel('bottom', '时间 (秒)')
        plot_widget.showGrid(x=True, y=True, alpha=0.3)
        
        if not history_data:
            # 无数据时显示占位文本
            text_item = pg.TextItem('暂无数据', anchor=(0.5, 0.5), color=(150, 150, 150))
            text_item.setPos(0.5, 0.5)
            plot_widget.addItem(text_item)
            plot_widget.setXRange(0, 1)
            plot_widget.setYRange(0, 1)
        else:
            # 分离时间戳和专注率
            timestamps = np.array([item[0] for item in history_data])
            attention_rates = np.array([item[1] for item in history_data])
            
            # 绘制折线图
            plot_widget.plot(
                timestamps, 
                attention_rates, 
                pen=pg.mkPen(color='b', width=2),
                name='专注率'
            )
            
            # 添加填充区域
            fill_curve = pg.PlotCurveItem(
                timestamps,
                attention_rates,
                pen=None,
                brush=(0, 0, 255, 50)
            )
            plot_widget.addItem(fill_curve)
            
            # 添加参考线（50%基准线）
            ref_line = pg.InfiniteLine(
                pos=0.5,
                angle=0,
                pen=pg.mkPen(color='r', width=1, style=pg.QtCore.Qt.DashLine),
                label='50%基准线'
            )
            plot_widget.addItem(ref_line)
            
            # 设置y轴范围
            plot_widget.setYRange(0, 1)
            
            # 添加图例
            plot_widget.addLegend()
        
        return plot_widget
    
    def create_behavior_distribution_chart(self, statistics: Dict[str, Any]) -> pg.PlotWidget:
        """
        创建行为分布图表（PyQtGraph版本 - 使用柱状图代替饼图）
        
        需求 5.1: 使用PyQtGraph替代matplotlib进行图表渲染
        
        注意：PyQtGraph不直接支持饼图，使用柱状图作为替代
        
        Args:
            statistics: 统计数据字典，包含state_distribution字段
            
        Returns:
            PyQtGraph PlotWidget对象
        """
        # 创建图表
        plot_widget = pg.PlotWidget()
        plot_widget.setBackground('w')
        plot_widget.setTitle('学生行为状态分布', size='14pt')
        plot_widget.setLabel('left', '人数')
        plot_widget.setLabel('bottom', '行为状态')
        plot_widget.showGrid(y=True, alpha=0.3)
        
        # 获取状态分布数据
        state_distribution = statistics.get('state_distribution', {})
        
        if not state_distribution or sum(state_distribution.values()) == 0:
            # 无数据时显示占位文本
            text_item = pg.TextItem('暂无数据', anchor=(0.5, 0.5), color=(150, 150, 150))
            text_item.setPos(0.5, 0.5)
            plot_widget.addItem(text_item)
        else:
            # 准备数据
            states = []
            counts = []
            colors = []
            labels = []
            
            for i, state in enumerate(BehaviorState.get_all_states()):
                count = state_distribution.get(state, 0)
                if count > 0:
                    states.append(i)
                    counts.append(count)
                    
                    # 获取颜色
                    rgb = self.color_map.get(state, (255, 255, 255))
                    # 转换BGR到RGB
                    color_rgb = (rgb[2], rgb[1], rgb[0])
                    colors.append(color_rgb)
                    
                    # 获取标签
                    labels.append(BehaviorState.get_name(state.value))
            
            # 创建柱状图
            bar_graph = pg.BarGraphItem(
                x=states,
                height=counts,
                width=0.6,
                brushes=colors
            )
            plot_widget.addItem(bar_graph)
            
            # 设置x轴标签
            x_ticks = [(i, label) for i, label in zip(states, labels)]
            axis = plot_widget.getAxis('bottom')
            axis.setTicks([x_ticks])
            
            # 设置y轴范围
            if counts:
                plot_widget.setYRange(0, max(counts) * 1.1)
        
        return plot_widget
    
    def create_student_timeline_chart(self, track_data: StudentTrackData) -> pg.PlotWidget:
        """
        创建学生行为时间线图（PyQtGraph版本）
        
        需求 5.1: 使用PyQtGraph替代matplotlib进行图表渲染
        需求 5.4: 支持大数据量的高效可视化
        
        Args:
            track_data: 学生跟踪数据对象
            
        Returns:
            PyQtGraph PlotWidget对象
        """
        # 创建图表
        plot_widget = pg.PlotWidget()
        plot_widget.setBackground('w')
        plot_widget.setTitle(f'学生 ID:{track_data.track_id} 行为时间线', size='14pt')
        plot_widget.setLabel('left', '行为状态')
        plot_widget.setLabel('bottom', '时间 (秒)')
        plot_widget.showGrid(x=True, alpha=0.3)
        
        if not track_data.behavior_history:
            # 无数据时显示占位文本
            text_item = pg.TextItem('暂无数据', anchor=(0.5, 0.5), color=(150, 150, 150))
            text_item.setPos(0.5, 0.5)
            plot_widget.addItem(text_item)
            plot_widget.setXRange(0, 1)
            plot_widget.setYRange(0, 1)
        else:
            # 准备时间线数据
            timestamps = []
            states = []
            colors = []
            
            for record in track_data.behavior_history:
                timestamps.append(record.timestamp)
                states.append(record.behavior_state.value)
                
                # 获取颜色
                rgb = self.color_map.get(record.behavior_state, (255, 255, 255))
                # 转换BGR到RGB
                color_rgb = (rgb[2], rgb[1], rgb[0])
                colors.append(color_rgb)
            
            # 绘制散点图
            scatter = pg.ScatterPlotItem(
                x=timestamps,
                y=states,
                size=10,
                brush=colors,
                pen=pg.mkPen(color='k', width=1)
            )
            plot_widget.addItem(scatter)
            
            # 绘制连接线
            plot_widget.plot(
                timestamps,
                states,
                pen=pg.mkPen(color=(0, 0, 0, 80), width=1)
            )
            
            # 设置y轴标签
            all_states = BehaviorState.get_all_states()
            state_labels = [(i, BehaviorState.get_name(i)) for i in range(len(all_states))]
            axis = plot_widget.getAxis('left')
            axis.setTicks([state_labels])
            
            # 添加统计信息文本
            info_text = f'总时长: {track_data.total_duration:.1f}秒\n'
            info_text += f'专注率: {track_data.get_attention_ratio()*100:.1f}%\n'
            info_text += f'状态切换: {track_data.switch_count}次'
            
            text_item = pg.TextItem(
                info_text,
                anchor=(0, 1),
                color=(0, 0, 0),
                fill=(255, 248, 220, 200)
            )
            text_item.setPos(min(timestamps) if timestamps else 0, max(states) if states else 0)
            plot_widget.addItem(text_item)
        
        return plot_widget
    
    def export_chart(self, plot_widget: pg.PlotWidget, output_path: str) -> bool:
        """
        导出图表为图片（PyQtGraph版本）
        
        Args:
            plot_widget: PyQtGraph PlotWidget对象
            output_path: 输出文件路径
            
        Returns:
            成功返回True，失败返回False
        """
        try:
            # 确保输出目录存在
            output_dir = Path(output_path).parent
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # 使用PyQtGraph的导出功能
            exporter = pg.exporters.ImageExporter(plot_widget.plotItem)
            exporter.parameters()['width'] = 1920  # 设置导出宽度
            exporter.export(output_path)
            
            return True
        except Exception as e:
            print(f"导出图表失败: {e}")
            return False
    
    def export_chart_to_numpy(self, plot_widget: pg.PlotWidget) -> Optional[np.ndarray]:
        """
        将图表导出为numpy数组
        
        Args:
            plot_widget: PyQtGraph PlotWidget对象
            
        Returns:
            图像的numpy数组，失败返回None
        """
        try:
            # 导出为QImage
            exporter = pg.exporters.ImageExporter(plot_widget.plotItem)
            exporter.parameters()['width'] = 1920
            qimage = exporter.export(toBytes=True)
            
            # 转换为numpy数组
            width = qimage.width()
            height = qimage.height()
            ptr = qimage.bits()
            ptr.setsize(qimage.byteCount())
            arr = np.array(ptr).reshape(height, width, 4)  # RGBA
            
            # 转换为BGR（OpenCV格式）
            bgr = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
            
            return bgr
        except Exception as e:
            print(f"导出图表到numpy数组失败: {e}")
            return None
