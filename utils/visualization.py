# -*- coding: utf-8 -*-
"""
可视化模块

提供视频帧绘制和统计图表生成功能。
"""

import cv2
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
from typing import List, Tuple, Dict, Any
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from core.behavior_state import BehaviorState
from core.track_result import TrackResult
from business.student_track_data import StudentTrackData

# 设置matplotlib使用非交互式后端
matplotlib.use('Agg')


class VisualizationModule:
    """
    可视化模块
    
    负责在视频帧上绘制检测结果，并生成统计图表。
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
        
        # 中文字体（PIL）
        self._pil_font = self._load_chinese_font(18)
        
        # 图表样式设置
        plt.rcParams['font.sans-serif'] = ['SimHei']  # 用来正常显示中文标签
        plt.rcParams['axes.unicode_minus'] = False     # 用来正常显示负号
    
    def _load_chinese_font(self, size: int = 18) -> ImageFont.FreeTypeFont:
        """加载中文字体，按优先级尝试系统字体"""
        font_candidates = [
            "C:/Windows/Fonts/msyh.ttc",    # 微软雅黑
            "C:/Windows/Fonts/simhei.ttf",  # 黑体
            "C:/Windows/Fonts/simsun.ttc",  # 宋体
            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
            "/System/Library/Fonts/PingFang.ttc",
        ]
        for path in font_candidates:
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
        return ImageFont.load_default()

    def _put_chinese_text(self, frame: np.ndarray, text: str,
                          pos: Tuple[int, int], color: Tuple[int, int, int],
                          bg_color: Tuple[int, int, int]) -> np.ndarray:
        """用 PIL 在 BGR numpy 帧上绘制中文文字（带背景色）"""
        img_pil = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)
        x, y = pos
        # 计算文字尺寸
        bbox = draw.textbbox((x, y), text, font=self._pil_font)
        # 绘制背景矩形
        draw.rectangle(bbox, fill=bg_color[::-1])  # PIL 用 RGB
        # 绘制文字
        draw.text((x, y), text, font=self._pil_font, fill=(255, 255, 255))
        return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)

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
        
        # 用 PIL 绘制中文标签（带背景）
        text_y = max(y1 - 22, 0)
        frame = self._put_chinese_text(frame, label, (x1, text_y), (255, 255, 255), color)
        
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
        
        # 调试：输出前5个跟踪结果的行为状态
        if not hasattr(self, '_viz_debug_count'):
            self._viz_debug_count = 0
        
        if tracks and self._viz_debug_count < 5:
            for i, track in enumerate(tracks[:3]):  # 只输出前3个
                color = self.color_map.get(track.behavior_state, (255, 255, 255))
                print(f"[VisualizationModule] Track {i}: behavior_state={track.behavior_state}, "
                      f"type={type(track.behavior_state)}, color={color}, "
                      f"in_map={track.behavior_state in self.color_map}")
            self._viz_debug_count += 1
        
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
    
    def create_attention_chart(self, history_data: List[Tuple[float, float]]) -> plt.Figure:
        """
        创建专注率折线图
        
        Args:
            history_data: 专注率历史数据列表，每个元素为 (时间戳, 专注率)
            
        Returns:
            matplotlib Figure对象
        """
        fig, ax = plt.subplots(figsize=(10, 6))
        
        if not history_data:
            ax.text(0.5, 0.5, '暂无数据', 
                   horizontalalignment='center',
                   verticalalignment='center',
                   transform=ax.transAxes,
                   fontsize=14)
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
        else:
            # 分离时间戳和专注率
            timestamps = [item[0] for item in history_data]
            attention_rates = [item[1] for item in history_data]
            
            # 绘制折线图
            ax.plot(timestamps, attention_rates, 'b-', linewidth=2, label='专注率')
            ax.fill_between(timestamps, attention_rates, alpha=0.3)
            
            # 添加参考线
            ax.axhline(y=0.5, color='r', linestyle='--', linewidth=1, label='50%基准线')
            
            # 设置标签和标题
            ax.set_xlabel('时间 (秒)', fontsize=12)
            ax.set_ylabel('专注率', fontsize=12)
            ax.set_title('班级专注率变化趋势', fontsize=14, fontweight='bold')
            ax.set_ylim(0, 1)
            ax.grid(True, alpha=0.3)
            ax.legend()
        
        plt.tight_layout()
        return fig
    
    def create_behavior_distribution_chart(self, statistics: Dict[str, Any]) -> plt.Figure:
        """
        创建行为分布饼图
        
        Args:
            statistics: 统计数据字典，包含state_distribution字段
            
        Returns:
            matplotlib Figure对象
        """
        fig, ax = plt.subplots(figsize=(8, 8))
        
        # 获取状态分布数据
        state_distribution = statistics.get('state_distribution', {})
        
        if not state_distribution or sum(state_distribution.values()) == 0:
            ax.text(0.5, 0.5, '暂无数据', 
                   horizontalalignment='center',
                   verticalalignment='center',
                   transform=ax.transAxes,
                   fontsize=14)
        else:
            # 准备数据
            labels = []
            sizes = []
            colors = []
            
            for state in BehaviorState.get_all_states():
                count = state_distribution.get(state, 0)
                if count > 0:
                    labels.append(BehaviorState.get_name(state.value))
                    sizes.append(count)
                    # 将RGB转换为0-1范围
                    rgb = self.color_map.get(state, (255, 255, 255))
                    colors.append(tuple(c/255.0 for c in rgb))
            
            # 绘制饼图
            wedges, texts, autotexts = ax.pie(sizes, labels=labels, colors=colors,
                                              autopct='%1.1f%%', startangle=90)
            
            # 设置文本样式
            for text in texts:
                text.set_fontsize(12)
            for autotext in autotexts:
                autotext.set_color('white')
                autotext.set_fontweight('bold')
                autotext.set_fontsize(10)
            
            ax.set_title('学生行为状态分布', fontsize=14, fontweight='bold')
        
        plt.tight_layout()
        return fig
    
    def create_student_timeline_chart(self, track_data: StudentTrackData) -> plt.Figure:
        """
        创建学生行为时间线图
        
        Args:
            track_data: 学生跟踪数据对象
            
        Returns:
            matplotlib Figure对象
        """
        fig, ax = plt.subplots(figsize=(12, 6))
        
        if not track_data.behavior_history:
            ax.text(0.5, 0.5, '暂无数据', 
                   horizontalalignment='center',
                   verticalalignment='center',
                   transform=ax.transAxes,
                   fontsize=14)
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
        else:
            # 准备时间线数据
            timestamps = []
            states = []
            colors = []
            
            for record in track_data.behavior_history:
                timestamps.append(record.timestamp)
                states.append(record.behavior_state.value)
                rgb = self.color_map.get(record.behavior_state, (255, 255, 255))
                colors.append(tuple(c/255.0 for c in rgb))
            
            # 绘制散点图
            ax.scatter(timestamps, states, c=colors, s=100, alpha=0.6, edgecolors='black')
            
            # 绘制连接线
            ax.plot(timestamps, states, 'k-', alpha=0.3, linewidth=1)
            
            # 设置y轴标签
            state_labels = [BehaviorState.get_name(i) for i in range(len(BehaviorState.get_all_states()))]
            ax.set_yticks(range(len(state_labels)))
            ax.set_yticklabels(state_labels)
            
            # 设置标签和标题
            ax.set_xlabel('时间 (秒)', fontsize=12)
            ax.set_ylabel('行为状态', fontsize=12)
            ax.set_title(f'学生 ID:{track_data.track_id} 行为时间线', fontsize=14, fontweight='bold')
            ax.grid(True, alpha=0.3, axis='x')
            
            # 添加统计信息
            info_text = f'总时长: {track_data.total_duration:.1f}秒\n'
            info_text += f'专注率: {track_data.get_attention_ratio()*100:.1f}%\n'
            info_text += f'状态切换: {track_data.switch_count}次'
            ax.text(0.02, 0.98, info_text,
                   transform=ax.transAxes,
                   fontsize=10,
                   verticalalignment='top',
                   bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
        
        plt.tight_layout()
        return fig
    
    def export_chart(self, figure: plt.Figure, output_path: str) -> bool:
        """
        导出图表为图片
        
        Args:
            figure: matplotlib Figure对象
            output_path: 输出文件路径
            
        Returns:
            成功返回True，失败返回False
        """
        try:
            # 确保输出目录存在
            output_dir = Path(output_path).parent
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # 保存图表
            figure.savefig(output_path, dpi=300, bbox_inches='tight')
            plt.close(figure)
            
            return True
        except Exception as e:
            print(f"导出图表失败: {e}")
            plt.close(figure)
            return False
