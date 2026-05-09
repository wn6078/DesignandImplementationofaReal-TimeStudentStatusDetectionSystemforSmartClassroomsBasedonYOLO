# -*- coding: utf-8 -*-
"""
性能数据管理器

负责性能历史数据的管理、存储和检索。

需求 2.3: THE Performance_Monitor SHALL 提供性能历史数据的可视化展示
需求 2.4: THE Performance_Monitor SHALL 支持性能数据的导出功能
"""

import sqlite3
import json
import csv
from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta
from pathlib import Path
import threading

from core.performance_monitor import PerformanceMetrics
from utils.log_manager import SystemMonitorLogger


class PerformanceDataManager:
    """性能数据管理器
    
    负责性能历史数据的持久化存储和管理
    需求 2.3: 提供性能历史数据的可视化展示
    需求 2.4: 支持性能数据的导出功能
    """
    
    def __init__(self, db_path: str = "data/performance_history.db"):
        """初始化性能数据管理器
        
        Args:
            db_path: 数据库文件路径
        """
        self.db_path = db_path
        self._lock = threading.RLock()
        
        # 确保数据库目录存在
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        
        # 初始化数据库
        self._init_database()
        
        # 日志记录器
        self.logger = SystemMonitorLogger("performance_data_manager")
        
        self.logger.logger.info("性能数据管理器初始化完成")
    
    def _init_database(self) -> None:
        """初始化数据库表结构"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # 创建性能指标表
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS performance_metrics (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp REAL NOT NULL,
                        fps REAL DEFAULT 0,
                        cpu_usage REAL DEFAULT 0,
                        memory_usage_mb REAL DEFAULT 0,
                        inference_time_ms REAL DEFAULT 0,
                        queue_size INTEGER DEFAULT 0,
                        batch_size INTEGER DEFAULT 0,
                        throughput_fps REAL DEFAULT 0,
                        detection_latency_ms REAL DEFAULT 0,
                        tracking_latency_ms REAL DEFAULT 0,
                        database_latency_ms REAL DEFAULT 0,
                        cache_hit_rate REAL DEFAULT 0,
                        active_threads INTEGER DEFAULT 0,
                        disk_usage_mb REAL DEFAULT 0,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                
                # 创建索引以提高查询性能
                cursor.execute('''
                    CREATE INDEX IF NOT EXISTS idx_timestamp 
                    ON performance_metrics(timestamp)
                ''')
                
                cursor.execute('''
                    CREATE INDEX IF NOT EXISTS idx_created_at 
                    ON performance_metrics(created_at)
                ''')
                
                conn.commit()
                
        except Exception as e:
            self.logger.logger.error(f"初始化数据库失败: {str(e)}")
            raise
    
    def save_metrics(self, metrics: PerformanceMetrics) -> bool:
        """保存性能指标到数据库
        
        Args:
            metrics: 性能指标数据
            
        Returns:
            bool: 保存是否成功
        """
        try:
            with self._lock:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    cursor.execute('''
                        INSERT INTO performance_metrics (
                            timestamp, fps, cpu_usage, memory_usage_mb,
                            inference_time_ms, queue_size, batch_size,
                            throughput_fps, detection_latency_ms, tracking_latency_ms,
                            database_latency_ms, cache_hit_rate, active_threads,
                            disk_usage_mb
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        metrics.timestamp, metrics.fps, metrics.cpu_usage,
                        metrics.memory_usage_mb, metrics.inference_time_ms,
                        metrics.queue_size, metrics.batch_size, metrics.throughput_fps,
                        metrics.detection_latency_ms, metrics.tracking_latency_ms,
                        metrics.database_latency_ms, metrics.cache_hit_rate,
                        metrics.active_threads, metrics.disk_usage_mb
                    ))
                    
                    conn.commit()
                    return True
                    
        except Exception as e:
            self.logger.logger.error(f"保存性能指标失败: {str(e)}")
            return False
    
    def get_metrics_by_time_range(self, 
                                 start_time: float, 
                                 end_time: float) -> List[PerformanceMetrics]:
        """根据时间范围获取性能指标
        
        Args:
            start_time: 开始时间戳
            end_time: 结束时间戳
            
        Returns:
            List[PerformanceMetrics]: 性能指标列表
        """
        try:
            with self._lock:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    cursor.execute('''
                        SELECT timestamp, fps, cpu_usage, memory_usage_mb,
                               inference_time_ms, queue_size, batch_size,
                               throughput_fps, detection_latency_ms, tracking_latency_ms,
                               database_latency_ms, cache_hit_rate, active_threads,
                               disk_usage_mb
                        FROM performance_metrics
                        WHERE timestamp BETWEEN ? AND ?
                        ORDER BY timestamp ASC
                    ''', (start_time, end_time))
                    
                    results = []
                    for row in cursor.fetchall():
                        metrics = PerformanceMetrics(
                            timestamp=row[0],
                            fps=row[1],
                            cpu_usage=row[2],
                            memory_usage_mb=row[3],
                            inference_time_ms=row[4],
                            queue_size=row[5],
                            batch_size=row[6],
                            throughput_fps=row[7],
                            detection_latency_ms=row[8],
                            tracking_latency_ms=row[9],
                            database_latency_ms=row[10],
                            cache_hit_rate=row[11],
                            active_threads=row[12],
                            disk_usage_mb=row[13]
                        )
                        results.append(metrics)
                    
                    return results
                    
        except Exception as e:
            self.logger.logger.error(f"获取性能指标失败: {str(e)}")
            return []
    
    def get_recent_metrics(self, duration_seconds: int = 3600) -> List[PerformanceMetrics]:
        """获取最近的性能指标
        
        Args:
            duration_seconds: 时间段长度（秒）
            
        Returns:
            List[PerformanceMetrics]: 性能指标列表
        """
        end_time = datetime.now().timestamp()
        start_time = end_time - duration_seconds
        
        return self.get_metrics_by_time_range(start_time, end_time)
    
    def get_performance_summary(self, duration_seconds: int = 3600) -> Dict[str, Any]:
        """获取性能摘要统计
        
        Args:
            duration_seconds: 统计时间段（秒）
            
        Returns:
            Dict[str, Any]: 性能摘要数据
        """
        try:
            metrics_list = self.get_recent_metrics(duration_seconds)
            
            if not metrics_list:
                return {}
            
            # 计算统计值
            fps_values = [m.fps for m in metrics_list if m.fps > 0]
            cpu_values = [m.cpu_usage for m in metrics_list]
            memory_values = [m.memory_usage_mb for m in metrics_list]
            inference_values = [m.inference_time_ms for m in metrics_list]
            throughput_values = [m.throughput_fps for m in metrics_list if m.throughput_fps > 0]
            
            summary = {
                'total_data_points': len(metrics_list),
                'time_range_seconds': duration_seconds,
                'start_time': metrics_list[0].timestamp if metrics_list else 0,
                'end_time': metrics_list[-1].timestamp if metrics_list else 0
            }
            
            # FPS统计
            if fps_values:
                summary.update({
                    'avg_fps': sum(fps_values) / len(fps_values),
                    'max_fps': max(fps_values),
                    'min_fps': min(fps_values)
                })
            
            # CPU统计
            if cpu_values:
                summary.update({
                    'avg_cpu_usage': sum(cpu_values) / len(cpu_values),
                    'max_cpu_usage': max(cpu_values),
                    'min_cpu_usage': min(cpu_values)
                })
            
            # 内存统计
            if memory_values:
                summary.update({
                    'avg_memory_mb': sum(memory_values) / len(memory_values),
                    'max_memory_mb': max(memory_values),
                    'min_memory_mb': min(memory_values)
                })
            
            # 推理时间统计
            if inference_values:
                summary.update({
                    'avg_inference_ms': sum(inference_values) / len(inference_values),
                    'max_inference_ms': max(inference_values),
                    'min_inference_ms': min(inference_values)
                })
            
            # 吞吐量统计
            if throughput_values:
                summary.update({
                    'avg_throughput_fps': sum(throughput_values) / len(throughput_values),
                    'max_throughput_fps': max(throughput_values),
                    'min_throughput_fps': min(throughput_values)
                })
            
            return summary
            
        except Exception as e:
            self.logger.logger.error(f"获取性能摘要失败: {str(e)}")
            return {}
    
    def export_to_json(self, filepath: str, duration_seconds: int = 3600) -> bool:
        """导出性能数据到JSON文件
        
        Args:
            filepath: 导出文件路径
            duration_seconds: 导出时间段（秒）
            
        Returns:
            bool: 导出是否成功
        """
        try:
            metrics_list = self.get_recent_metrics(duration_seconds)
            
            # 转换为可序列化的字典列表
            export_data = {
                'export_time': datetime.now().isoformat(),
                'duration_seconds': duration_seconds,
                'total_records': len(metrics_list),
                'summary': self.get_performance_summary(duration_seconds),
                'metrics': []
            }
            
            for metrics in metrics_list:
                export_data['metrics'].append({
                    'timestamp': metrics.timestamp,
                    'datetime': datetime.fromtimestamp(metrics.timestamp).isoformat(),
                    'fps': metrics.fps,
                    'cpu_usage': metrics.cpu_usage,
                    'memory_usage_mb': metrics.memory_usage_mb,
                    'inference_time_ms': metrics.inference_time_ms,
                    'queue_size': metrics.queue_size,
                    'batch_size': metrics.batch_size,
                    'throughput_fps': metrics.throughput_fps,
                    'detection_latency_ms': metrics.detection_latency_ms,
                    'tracking_latency_ms': metrics.tracking_latency_ms,
                    'database_latency_ms': metrics.database_latency_ms,
                    'cache_hit_rate': metrics.cache_hit_rate,
                    'active_threads': metrics.active_threads,
                    'disk_usage_mb': metrics.disk_usage_mb
                })
            
            # 写入JSON文件
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)
            
            self.logger.logger.info(f"性能数据已导出到JSON: {filepath}")
            return True
            
        except Exception as e:
            self.logger.logger.error(f"导出JSON失败: {str(e)}")
            return False
    
    def export_to_csv(self, filepath: str, duration_seconds: int = 3600) -> bool:
        """导出性能数据到CSV文件
        
        Args:
            filepath: 导出文件路径
            duration_seconds: 导出时间段（秒）
            
        Returns:
            bool: 导出是否成功
        """
        try:
            metrics_list = self.get_recent_metrics(duration_seconds)
            
            if not metrics_list:
                return False
            
            # 写入CSV文件
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            with open(filepath, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                
                # 写入表头
                writer.writerow([
                    'timestamp', 'datetime', 'fps', 'cpu_usage', 'memory_usage_mb',
                    'inference_time_ms', 'queue_size', 'batch_size',
                    'throughput_fps', 'detection_latency_ms', 'tracking_latency_ms',
                    'database_latency_ms', 'cache_hit_rate', 'active_threads',
                    'disk_usage_mb'
                ])
                
                # 写入数据
                for metrics in metrics_list:
                    writer.writerow([
                        metrics.timestamp,
                        datetime.fromtimestamp(metrics.timestamp).isoformat(),
                        metrics.fps,
                        metrics.cpu_usage,
                        metrics.memory_usage_mb,
                        metrics.inference_time_ms,
                        metrics.queue_size,
                        metrics.batch_size,
                        metrics.throughput_fps,
                        metrics.detection_latency_ms,
                        metrics.tracking_latency_ms,
                        metrics.database_latency_ms,
                        metrics.cache_hit_rate,
                        metrics.active_threads,
                        metrics.disk_usage_mb
                    ])
            
            self.logger.logger.info(f"性能数据已导出到CSV: {filepath}")
            return True
            
        except Exception as e:
            self.logger.logger.error(f"导出CSV失败: {str(e)}")
            return False
    
    def cleanup_old_data(self, days_to_keep: int = 30) -> int:
        """清理旧的性能数据
        
        Args:
            days_to_keep: 保留的天数
            
        Returns:
            int: 删除的记录数
        """
        try:
            cutoff_time = (datetime.now() - timedelta(days=days_to_keep)).timestamp()
            
            with self._lock:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    # 删除旧数据
                    cursor.execute('''
                        DELETE FROM performance_metrics
                        WHERE timestamp < ?
                    ''', (cutoff_time,))
                    
                    deleted_count = cursor.rowcount
                    conn.commit()
                    
                    self.logger.logger.info(f"清理了 {deleted_count} 条旧的性能数据")
                    return deleted_count
                    
        except Exception as e:
            self.logger.logger.error(f"清理旧数据失败: {str(e)}")
            return 0
    
    def get_database_stats(self) -> Dict[str, Any]:
        """获取数据库统计信息
        
        Returns:
            Dict[str, Any]: 数据库统计信息
        """
        try:
            with self._lock:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    # 总记录数
                    cursor.execute('SELECT COUNT(*) FROM performance_metrics')
                    total_records = cursor.fetchone()[0]
                    
                    # 最早和最晚的记录时间
                    cursor.execute('''
                        SELECT MIN(timestamp), MAX(timestamp) 
                        FROM performance_metrics
                    ''')
                    min_time, max_time = cursor.fetchone()
                    
                    # 数据库文件大小
                    db_size = Path(self.db_path).stat().st_size if Path(self.db_path).exists() else 0
                    
                    return {
                        'total_records': total_records,
                        'earliest_record': min_time,
                        'latest_record': max_time,
                        'database_size_bytes': db_size,
                        'database_size_mb': db_size / (1024 * 1024),
                        'time_span_days': (max_time - min_time) / 86400 if min_time and max_time else 0
                    }
                    
        except Exception as e:
            self.logger.logger.error(f"获取数据库统计失败: {str(e)}")
            return {}
    
    def cleanup(self) -> None:
        """清理资源"""
        try:
            # 执行数据库优化
            with sqlite3.connect(self.db_path) as conn:
                conn.execute('VACUUM')
                conn.commit()
            
            self.logger.logger.info("性能数据管理器资源已清理")
            
        except Exception as e:
            self.logger.logger.warning(f"清理性能数据管理器资源时出错: {str(e)}")