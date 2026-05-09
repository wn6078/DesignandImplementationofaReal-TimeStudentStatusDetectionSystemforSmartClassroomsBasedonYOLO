# 基于YOLO的智慧课堂学生状态实时检测系统设计与实现

一个基于计算机视觉的课堂学生行为分析系统，用于实时检测、跟踪和分析学生的课堂行为状态。

## 功能特性

- **实时视频分析**: 支持摄像头和视频文件输入
- **学生检测**: 基于 YOLO11 (Ultralytics) 的目标检测
- **多目标跟踪**: 基于 ByteTrack 的学生跟踪
- **6类行为识别**: 专注、走神、低头、举手、使用电子设备、睡觉/趴桌
- **双页面界面**: 首页实时监控 + 仪表盘数据分析
- **实时统计图表**: 饼图、折线图实时更新
- **告警系统**: 支持个体和班级级别的告警规则
- **数据持久化**: SQLite 数据库存储分析结果
- **报告导出**: 支持导出 Excel/CSV 分析报告

## 系统要求

- Python 3.10+
- PyQt5
- OpenCV
- PyTorch
- Ultralytics (YOLO11)

## 安装

1. 克隆项目
```bash
git clone <repository-url>
cd classroom-behavior-analysis
```

2. 安装依赖
```bash
pip install -r requirements.txt
```

3. 配置系统
编辑 `config.yaml` 文件，根据需要调整配置参数。

4. 放置模型文件
将训练好的 YOLO11 模型文件 `best.pt` 放置到 `models/` 目录下。

## 使用方法

### 启动应用

```bash
python main.py
```

### 基本操作

1. **选择视频源**: 点击"选择视频源"按钮，选择摄像头或视频文件
2. **开始分析**: 点击"启动"按钮开始实时分析
3. **查看统计**: 在首页查看实时统计，在仪表盘查看历史数据
4. **停止分析**: 点击"停止"按钮结束分析
5. **导出报告**: 点击"导出"按钮生成分析报告

## 项目结构

详细的项目结构说明请参考：[项目结构文档](docs/PROJECT_STRUCTURE.md)

```
classroom-behavior-analysis/
├── main.py                    # 应用程序入口
├── config.yaml                # 配置文件
├── requirements.txt           # Python依赖
├── README.md                  # 项目文档
├── .gitignore                 # Git忽略文件
│
├── core/                      # 核心处理层
├── business/                  # 业务逻辑层
├── gui/                       # 表示层（GUI组件）
├── data/                      # 数据持久层
├── utils/                     # 工具模块
├── plugins/                   # 插件系统
├── config/                    # 配置文件
│
├── models/                    # 模型文件
├── cache/                     # 缓存目录
├── logs/                      # 日志文件
├── detection_results/         # 检测结果
│
├── docs/                      # 文档
│   ├── PROJECT_STRUCTURE.md   # 详细项目结构说明
│   ├── START_HERE.md          # 快速开始指南
│   ├── reports/               # 各类报告文档
│   └── demos/                 # 演示代码
│
├── scripts/                   # 工具脚本
│   ├── detection/             # 检测脚本
│   ├── testing/               # 测试脚本
│   └── utilities/             # 工具脚本
│
├── tests/                     # 测试文件
│   ├── unit/                  # 单元测试
│   └── integration/           # 集成测试
│
├── .kiro/specs/               # 开发规格文档
│
├── 检测模块/                   # YOLO训练相关（独立）
└── 跟踪模块/                   # ByteTrack源码（独立）
```

## 配置说明

主要配置项（`config.yaml`）：

### 检测配置
```yaml
detection:
  model_path: models/best.pt
  model_type: yolo11
  device: cuda  # 或 cpu
  confidence_threshold: 0.5
  class_mapping:
    0: FOCUSED
    1: DISTRACTED
    2: HEAD_DOWN
    3: HAND_UP
    4: USING_DEVICE
    5: SLEEPING
```

### 跟踪配置
```yaml
tracking:
  track_thresh: 0.5
  track_buffer: 30
  match_thresh: 0.8
```

### GUI配置
```yaml
gui:
  window_width: 1400
  window_height: 900
  update_interval: 33
  chart_update_interval: 1000
  max_history_points: 10
  max_alerts: 50
  theme:
    default_theme: elegant_light
```

## 运行测试

```bash
pytest tests/
```

## 许可证

MIT License

## 联系方式

如有问题，请提交 Issue。
