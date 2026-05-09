# -*- coding: utf-8 -*-
"""
数据持久化模块

提供SQLite数据库操作功能，包括会话保存、数据查询和报告导出。
"""

import sqlite3
import os
import csv
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from utils.exceptions import DatabaseException
from utils.log_manager import LogManager
from business.behavior_record import BehaviorRecord
from core.behavior_state import BehaviorState


class DataPersistenceModule:
    """
    数据持久化模块
    
    负责将分析数据保存到SQLite数据库，支持查询历史记录和导出报告。
    
    Attributes:
        db_path: 数据库文件路径
        connection: 数据库连接对象
        logger: 日志记录器
    """
    
    def __init__(self, db_path: str = "data/classroom_analysis.db"):
        """
        初始化数据持久化模块
        
        Args:
            db_path: 数据库文件路径，默认为 data/classroom_analysis.db
        """
        self.db_path = db_path
        self.connection: Optional[sqlite3.Connection] = None
        self.logger = LogManager.setup_logger(
            'DataPersistence',
            'logs/persistence.log'
        )
    
    def connect(self):
        """
        连接数据库
        
        创建数据库连接，如果数据库文件不存在则自动创建。
        
        Raises:
            DatabaseException: 数据库连接失败时抛出
        """
        try:
            # 确保数据库目录存在
            db_dir = os.path.dirname(self.db_path)
            if db_dir and not os.path.exists(db_dir):
                os.makedirs(db_dir, exist_ok=True)
            
            # 连接数据库
            self.connection = sqlite3.connect(self.db_path)
            self.connection.row_factory = sqlite3.Row  # 使查询结果可以通过列名访问
            self.logger.info(f"成功连接到数据库: {self.db_path}")
            
        except sqlite3.Error as e:
            error_msg = f"数据库连接失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def init_database(self):
        """
        初始化数据库表结构
        
        创建所有必需的数据表，如果表已存在则不会重复创建。
        
        Raises:
            DatabaseException: 数据库初始化失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            cursor = self.connection.cursor()
            
            # 创建分析会话表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS analysis_sessions (
                    session_id TEXT PRIMARY KEY,
                    video_source TEXT,
                    source_type TEXT,
                    start_time REAL,
                    end_time REAL,
                    duration REAL,
                    total_students INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # 创建学生跟踪数据表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS student_tracks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    track_id INTEGER,
                    first_seen REAL,
                    last_seen REAL,
                    total_duration REAL,
                    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id)
                )
            """)
            
            # 创建行为记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS behavior_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    track_id INTEGER,
                    timestamp REAL,
                    frame_id INTEGER,
                    behavior_state INTEGER,
                    bbox_x1 REAL,
                    bbox_y1 REAL,
                    bbox_x2 REAL,
                    bbox_y2 REAL,
                    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id)
                )
            """)
            
            # 创建统计数据表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS statistics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    track_id INTEGER,
                    behavior_state INTEGER,
                    duration REAL,
                    count INTEGER,
                    percentage REAL,
                    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id)
                )
            """)
            
            # 创建告警记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alert_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    event_id TEXT,
                    timestamp REAL,
                    rule_id TEXT,
                    track_id INTEGER,
                    message TEXT,
                    severity TEXT,
                    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id)
                )
            """)
            
            self.connection.commit()
            self.logger.info("数据库表结构初始化成功")
            
            # 创建行为变化检测相关表
            self.create_behavior_change_tables()
            
        except sqlite3.Error as e:
            error_msg = f"数据库初始化失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)

    def save_session(self, session_data: dict) -> str:
        """
        保存分析会话
        
        Args:
            session_data: 会话数据字典，包含以下键：
                - session_id: 会话ID
                - video_source: 视频源路径或设备ID
                - source_type: 源类型 ('camera', 'video', 'rtsp')
                - start_time: 开始时间（时间戳）
                - end_time: 结束时间（时间戳）
                - duration: 持续时长（秒）
                - total_students: 学生总数
        
        Returns:
            会话ID
            
        Raises:
            DatabaseException: 保存失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            cursor = self.connection.cursor()
            
            # 先检查会话是否已存在
            cursor.execute("SELECT session_id FROM analysis_sessions WHERE session_id = ?", 
                          (session_data['session_id'],))
            existing = cursor.fetchone()
            
            if existing:
                # 如果已存在，则更新
                cursor.execute("""
                    UPDATE analysis_sessions 
                    SET video_source = ?, source_type = ?, start_time = ?, 
                        end_time = ?, duration = ?, total_students = ?
                    WHERE session_id = ?
                """, (
                    session_data['video_source'],
                    session_data['source_type'],
                    session_data['start_time'],
                    session_data['end_time'],
                    session_data['duration'],
                    session_data['total_students'],
                    session_data['session_id']
                ))
                self.logger.info(f"成功更新会话: {session_data['session_id']}")
            else:
                # 如果不存在，则插入
                cursor.execute("""
                    INSERT INTO analysis_sessions 
                    (session_id, video_source, source_type, start_time, end_time, duration, total_students)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    session_data['session_id'],
                    session_data['video_source'],
                    session_data['source_type'],
                    session_data['start_time'],
                    session_data['end_time'],
                    session_data['duration'],
                    session_data['total_students']
                ))
                self.logger.info(f"成功保存会话: {session_data['session_id']}")
            
            self.connection.commit()
            return session_data['session_id']
            
        except sqlite3.Error as e:
            error_msg = f"保存会话失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def save_tracking_data(self, session_id: str, tracking_data: dict):
        """
        保存跟踪数据
        
        Args:
            session_id: 会话ID
            tracking_data: 跟踪数据字典，键为track_id，值为包含以下键的字典：
                - track_id: 跟踪ID
                - first_seen: 首次出现时间
                - last_seen: 最后出现时间
                - total_duration: 总时长
        
        Raises:
            DatabaseException: 保存失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            cursor = self.connection.cursor()
            
            for track_id, data in tracking_data.items():
                cursor.execute("""
                    INSERT INTO student_tracks 
                    (session_id, track_id, first_seen, last_seen, total_duration)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    session_id,
                    track_id,
                    data.get('first_seen_time', 0.0),
                    data.get('last_seen_time', 0.0),
                    data.get('total_duration', 0.0)
                ))
            
            self.connection.commit()
            self.logger.info(f"成功保存 {len(tracking_data)} 条跟踪数据")
            
        except sqlite3.Error as e:
            error_msg = f"保存跟踪数据失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def save_behavior_records(self, session_id: str, records: List[BehaviorRecord]):
        """
        保存行为记录
        
        Args:
            session_id: 会话ID
            records: 行为记录列表，每条记录包含track_id属性
        
        Raises:
            DatabaseException: 保存失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            cursor = self.connection.cursor()
            
            for record in records:
                # 从记录中提取track_id（需要在调用时附加）
                track_id = getattr(record, 'track_id', None)
                
                cursor.execute("""
                    INSERT INTO behavior_records 
                    (session_id, track_id, timestamp, frame_id, behavior_state, 
                     bbox_x1, bbox_y1, bbox_x2, bbox_y2)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    session_id,
                    track_id,
                    record.timestamp,
                    record.frame_id,
                    int(record.behavior_state),
                    record.bbox[0],
                    record.bbox[1],
                    record.bbox[2],
                    record.bbox[3]
                ))
            
            self.connection.commit()
            self.logger.info(f"成功保存 {len(records)} 条行为记录")
            
        except sqlite3.Error as e:
            error_msg = f"保存行为记录失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def save_statistics(self, session_id: str, statistics: dict):
        """
        保存统计数据
        
        Args:
            session_id: 会话ID
            statistics: 统计数据字典，键为track_id，值为包含state_durations、state_counts等的字典
        
        Raises:
            DatabaseException: 保存失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            cursor = self.connection.cursor()
            
            for track_id, data in statistics.items():
                # 保存各状态的统计数据
                state_durations = data.get('state_durations', {})
                state_counts = data.get('state_counts', {})
                total_duration = data.get('total_duration', 0.0)
                
                for state_name, duration in state_durations.items():
                    # 将状态名称转换为状态ID
                    # 支持中文名称、英文名称和枚举名称
                    state_id = None
                    for state in BehaviorState.get_all_states():
                        # 检查中文名称
                        if BehaviorState.get_name(state) == state_name:
                            state_id = int(state)
                            break
                        # 检查英文名称
                        if BehaviorState.get_english_name(state) == state_name:
                            state_id = int(state)
                            break
                        # 检查枚举名称（如 "FOCUSED"）
                        if state.name == state_name:
                            state_id = int(state)
                            break
                    
                    if state_id is None:
                        self.logger.warning(f"未知的状态名称: {state_name}")
                        continue
                    
                    count = state_counts.get(state_name, 0)
                    percentage = (duration / total_duration * 100) if total_duration > 0 else 0.0
                    
                    cursor.execute("""
                        INSERT INTO statistics 
                        (session_id, track_id, behavior_state, duration, count, percentage)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        session_id,
                        track_id,
                        state_id,
                        duration,
                        count,
                        percentage
                    ))
            
            self.connection.commit()
            self.logger.info(f"成功保存统计数据")
            
        except sqlite3.Error as e:
            error_msg = f"保存统计数据失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)

    def query_sessions(self, start_date: str = None, end_date: str = None) -> List[dict]:
        """
        查询历史会话
        
        Args:
            start_date: 开始日期，格式 'YYYY-MM-DD'，可选
            end_time: 结束日期，格式 'YYYY-MM-DD'，可选
        
        Returns:
            会话列表，每个会话为一个字典
            
        Raises:
            DatabaseException: 查询失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            cursor = self.connection.cursor()
            
            # 构建查询SQL
            sql = "SELECT * FROM analysis_sessions WHERE 1=1"
            params = []
            
            if start_date:
                # 将日期字符串转换为时间戳
                start_timestamp = datetime.strptime(start_date, '%Y-%m-%d').timestamp()
                sql += " AND start_time >= ?"
                params.append(start_timestamp)
            
            if end_date:
                # 将日期字符串转换为时间戳（包含当天结束）
                end_timestamp = datetime.strptime(end_date + ' 23:59:59', '%Y-%m-%d %H:%M:%S').timestamp()
                sql += " AND start_time <= ?"
                params.append(end_timestamp)
            
            sql += " ORDER BY start_time DESC"
            
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            
            # 转换为字典列表
            sessions = []
            for row in rows:
                sessions.append({
                    'session_id': row['session_id'],
                    'video_source': row['video_source'],
                    'source_type': row['source_type'],
                    'start_time': row['start_time'],
                    'end_time': row['end_time'],
                    'duration': row['duration'],
                    'total_students': row['total_students'],
                    'created_at': row['created_at']
                })
            
            self.logger.info(f"查询到 {len(sessions)} 个会话")
            return sessions
            
        except sqlite3.Error as e:
            error_msg = f"查询会话失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def get_session_detail(self, session_id: str) -> dict:
        """
        获取会话详情
        
        Args:
            session_id: 会话ID
        
        Returns:
            会话详情字典，包含会话信息、跟踪数据、统计数据等
            
        Raises:
            DatabaseException: 查询失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            cursor = self.connection.cursor()
            
            # 查询会话基本信息
            cursor.execute("SELECT * FROM analysis_sessions WHERE session_id = ?", (session_id,))
            session_row = cursor.fetchone()
            
            if not session_row:
                raise DatabaseException(f"会话不存在: {session_id}")
            
            session_info = {
                'session_id': session_row['session_id'],
                'video_source': session_row['video_source'],
                'source_type': session_row['source_type'],
                'start_time': session_row['start_time'],
                'end_time': session_row['end_time'],
                'duration': session_row['duration'],
                'total_students': session_row['total_students'],
                'created_at': session_row['created_at']
            }
            
            # 查询跟踪数据
            cursor.execute("SELECT * FROM student_tracks WHERE session_id = ?", (session_id,))
            tracks = []
            for row in cursor.fetchall():
                tracks.append({
                    'track_id': row['track_id'],
                    'first_seen': row['first_seen'],
                    'last_seen': row['last_seen'],
                    'total_duration': row['total_duration']
                })
            
            # 查询统计数据
            cursor.execute("SELECT * FROM statistics WHERE session_id = ?", (session_id,))
            statistics = {}
            for row in cursor.fetchall():
                track_id = row['track_id']
                if track_id not in statistics:
                    statistics[track_id] = {
                        'state_durations': {},
                        'state_counts': {},
                        'state_percentages': {}
                    }
                
                # 使用枚举名称作为键（如 "FOCUSED"）
                state = BehaviorState(row['behavior_state'])
                state_name = state.name
                statistics[track_id]['state_durations'][state_name] = row['duration']
                statistics[track_id]['state_counts'][state_name] = row['count']
                statistics[track_id]['state_percentages'][state_name] = row['percentage']
            
            # 组装详情
            detail = {
                'session': session_info,
                'tracks': tracks,
                'statistics': statistics
            }
            
            self.logger.info(f"成功获取会话详情: {session_id}")
            return detail
            
        except sqlite3.Error as e:
            error_msg = f"获取会话详情失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def export_to_excel(self, session_id: str, output_path: str) -> bool:
        """
        导出为Excel
        
        Args:
            session_id: 会话ID
            output_path: 输出文件路径
        
        Returns:
            导出是否成功
            
        Raises:
            DatabaseException: 导出失败时抛出
        """
        try:
            # 尝试导入openpyxl
            try:
                from openpyxl import Workbook
            except ImportError:
                error_msg = "缺少 openpyxl 库，请安装: pip install openpyxl"
                self.logger.error(error_msg)
                raise DatabaseException(error_msg)
            
            # 获取会话详情
            detail = self.get_session_detail(session_id)
            
            # 创建工作簿
            wb = Workbook()
            
            # 创建会话信息工作表
            ws_session = wb.active
            ws_session.title = "会话信息"
            ws_session.append(['字段', '值'])
            for key, value in detail['session'].items():
                ws_session.append([key, str(value)])
            
            # 创建跟踪数据工作表
            ws_tracks = wb.create_sheet("跟踪数据")
            ws_tracks.append(['Track ID', '首次出现', '最后出现', '总时长'])
            for track in detail['tracks']:
                ws_tracks.append([
                    track['track_id'],
                    track['first_seen'],
                    track['last_seen'],
                    track['total_duration']
                ])
            
            # 创建统计数据工作表
            ws_stats = wb.create_sheet("统计数据")
            ws_stats.append(['Track ID', '行为状态', '时长', '次数', '占比(%)'])
            for track_id, stats in detail['statistics'].items():
                for state_name, duration in stats['state_durations'].items():
                    ws_stats.append([
                        track_id,
                        state_name,
                        duration,
                        stats['state_counts'].get(state_name, 0),
                        stats['state_percentages'].get(state_name, 0)
                    ])
            
            # 保存文件
            wb.save(output_path)
            self.logger.info(f"成功导出Excel: {output_path}")
            return True
            
        except Exception as e:
            error_msg = f"导出Excel失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def export_to_csv(self, session_id: str, output_dir: str) -> bool:
        """
        导出为CSV
        
        将会话数据导出为多个CSV文件（会话信息、跟踪数据、统计数据）。
        
        Args:
            session_id: 会话ID
            output_dir: 输出目录路径
        
        Returns:
            导出是否成功
            
        Raises:
            DatabaseException: 导出失败时抛出
        """
        try:
            # 确保输出目录存在
            if not os.path.exists(output_dir):
                os.makedirs(output_dir, exist_ok=True)
            
            # 获取会话详情
            detail = self.get_session_detail(session_id)
            
            # 导出会话信息
            session_file = os.path.join(output_dir, f"{session_id}_session.csv")
            with open(session_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['字段', '值'])
                for key, value in detail['session'].items():
                    writer.writerow([key, str(value)])
            
            # 导出跟踪数据
            tracks_file = os.path.join(output_dir, f"{session_id}_tracks.csv")
            with open(tracks_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['Track ID', '首次出现', '最后出现', '总时长'])
                for track in detail['tracks']:
                    writer.writerow([
                        track['track_id'],
                        track['first_seen'],
                        track['last_seen'],
                        track['total_duration']
                    ])
            
            # 导出统计数据
            stats_file = os.path.join(output_dir, f"{session_id}_statistics.csv")
            with open(stats_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['Track ID', '行为状态', '时长', '次数', '占比(%)'])
                for track_id, stats in detail['statistics'].items():
                    for state_name, duration in stats['state_durations'].items():
                        writer.writerow([
                            track_id,
                            state_name,
                            duration,
                            stats['state_counts'].get(state_name, 0),
                            stats['state_percentages'].get(state_name, 0)
                        ])
            
            self.logger.info(f"成功导出CSV到目录: {output_dir}")
            return True
            
        except Exception as e:
            error_msg = f"导出CSV失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def create_behavior_change_tables(self):
        """
        创建行为变化检测相关的数据表
        
        Raises:
            DatabaseException: 创建表失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            cursor = self.connection.cursor()
            
            # 创建行为变化记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS behavior_change_records (
                    record_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    track_id INTEGER NOT NULL,
                    detection_time REAL NOT NULL,
                    change_type INTEGER NOT NULL,
                    severity REAL NOT NULL,
                    metrics TEXT NOT NULL,
                    description TEXT,
                    alert_level INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES analysis_sessions(session_id)
                )
            """)
            
            # 创建索引
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_behavior_change_session 
                ON behavior_change_records(session_id)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_behavior_change_track 
                ON behavior_change_records(track_id)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_behavior_change_time 
                ON behavior_change_records(detection_time)
            """)
            
            # 创建检测配置表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS detection_config (
                    config_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    config_name TEXT NOT NULL UNIQUE,
                    detection_interval INTEGER NOT NULL,
                    config_data TEXT NOT NULL,
                    is_active BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            self.connection.commit()
            self.logger.info("行为变化检测表创建成功")
            
        except sqlite3.Error as e:
            error_msg = f"创建行为变化检测表失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def save_behavior_change_record(self, session_id: str, record):
        """
        保存行为变化记录
        
        Args:
            session_id: 会话ID
            record: BehaviorChangeRecord实例
        
        Raises:
            DatabaseException: 保存失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            import json
            cursor = self.connection.cursor()
            
            metrics_json = json.dumps(record.metrics)
            
            cursor.execute("""
                INSERT INTO behavior_change_records 
                (record_id, session_id, track_id, detection_time, change_type, 
                 severity, metrics, description, alert_level)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                record.record_id,
                session_id,
                record.track_id,
                record.detection_time,
                int(record.change_type),
                record.severity,
                metrics_json,
                record.description,
                int(record.alert_level) if record.alert_level is not None else None
            ))
            
            self.connection.commit()
            self.logger.debug(f"成功保存行为变化记录: {record.record_id}")
            
        except sqlite3.Error as e:
            error_msg = f"保存行为变化记录失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def save_batch_behavior_change_records(self, session_id: str, records: list):
        """
        批量保存行为变化记录
        
        Args:
            session_id: 会话ID
            records: BehaviorChangeRecord列表
        
        Raises:
            DatabaseException: 保存失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        if not records:
            return
        
        try:
            import json
            cursor = self.connection.cursor()
            
            data = [
                (
                    r.record_id,
                    session_id,
                    r.track_id,
                    r.detection_time,
                    int(r.change_type),
                    r.severity,
                    json.dumps(r.metrics),
                    r.description,
                    int(r.alert_level) if r.alert_level is not None else None
                )
                for r in records
            ]
            
            cursor.executemany("""
                INSERT INTO behavior_change_records 
                (record_id, session_id, track_id, detection_time, change_type, 
                 severity, metrics, description, alert_level)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, data)
            
            self.connection.commit()
            self.logger.info(f"成功批量保存 {len(records)} 条行为变化记录")
            
        except sqlite3.Error as e:
            error_msg = f"批量保存行为变化记录失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def get_behavior_change_records(self, session_id: str, track_id: Optional[int] = None,
                                    start_time: Optional[float] = None, 
                                    end_time: Optional[float] = None) -> list:
        """
        查询行为变化记录
        
        Args:
            session_id: 会话ID
            track_id: 学生跟踪ID（可选）
            start_time: 开始时间（可选）
            end_time: 结束时间（可选）
        
        Returns:
            记录列表
        
        Raises:
            DatabaseException: 查询失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            cursor = self.connection.cursor()
            
            sql = "SELECT * FROM behavior_change_records WHERE session_id = ?"
            params = [session_id]
            
            if track_id is not None:
                sql += " AND track_id = ?"
                params.append(track_id)
            
            if start_time is not None:
                sql += " AND detection_time >= ?"
                params.append(start_time)
            
            if end_time is not None:
                sql += " AND detection_time <= ?"
                params.append(end_time)
            
            sql += " ORDER BY detection_time"
            
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            
            # 转换为字典列表
            results = []
            for row in rows:
                import json
                results.append({
                    'record_id': row['record_id'],
                    'session_id': row['session_id'],
                    'track_id': row['track_id'],
                    'detection_time': row['detection_time'],
                    'change_type': row['change_type'],
                    'severity': row['severity'],
                    'metrics': json.loads(row['metrics']),
                    'description': row['description'],
                    'alert_level': row['alert_level'],
                    'created_at': row['created_at']
                })
            
            return results
            
        except sqlite3.Error as e:
            error_msg = f"查询行为变化记录失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def save_detection_config(self, config_name: str, detection_interval: int, 
                             config_data: dict):
        """
        保存检测配置
        
        Args:
            config_name: 配置名称
            detection_interval: 检测间隔（秒）
            config_data: 配置数据字典
        
        Raises:
            DatabaseException: 保存失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            import json
            cursor = self.connection.cursor()
            
            config_json = json.dumps(config_data)
            
            cursor.execute("""
                INSERT OR REPLACE INTO detection_config 
                (config_name, detection_interval, config_data, is_active, updated_at)
                VALUES (?, ?, ?, 1, CURRENT_TIMESTAMP)
            """, (config_name, detection_interval, config_json))
            
            self.connection.commit()
            self.logger.info(f"成功保存检测配置: {config_name}")
            
        except sqlite3.Error as e:
            error_msg = f"保存检测配置失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def get_active_detection_config(self) -> Optional[dict]:
        """
        获取活跃的检测配置
        
        Returns:
            配置字典或None
        
        Raises:
            DatabaseException: 查询失败时抛出
        """
        if not self.connection:
            raise DatabaseException("数据库未连接，请先调用 connect() 方法")
        
        try:
            import json
            cursor = self.connection.cursor()
            
            cursor.execute("""
                SELECT * FROM detection_config WHERE is_active = 1 
                ORDER BY updated_at DESC LIMIT 1
            """)
            
            row = cursor.fetchone()
            
            if row:
                return {
                    'config_id': row['config_id'],
                    'config_name': row['config_name'],
                    'detection_interval': row['detection_interval'],
                    'config_data': json.loads(row['config_data']),
                    'created_at': row['created_at'],
                    'updated_at': row['updated_at']
                }
            
            return None
            
        except sqlite3.Error as e:
            error_msg = f"获取检测配置失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseException(error_msg)
    
    def close(self):
        """
        关闭数据库连接
        """
        if self.connection:
            self.connection.close()
            self.connection = None
            self.logger.info("数据库连接已关闭")
