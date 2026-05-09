# -*- coding: utf-8 -*-
"""
数据库优化器模块

提供数据库性能优化功能，包括连接池管理、索引优化和查询缓存。
实现需求 3.1, 3.2, 3.3 的数据库性能优化。
"""

import sqlite3
import threading
import time
import hashlib
from typing import Dict, List, Optional, Any, Tuple, Union
from contextlib import contextmanager
from collections import OrderedDict
from dataclasses import dataclass
from utils.exceptions import DatabaseError
from utils.log_manager import LogManager


@dataclass
class QueryCacheEntry:
    """查询缓存条目"""
    result: Any
    timestamp: float
    access_count: int
    last_access: float


class ConnectionPool:
    """数据库连接池"""
    
    def __init__(self, db_path: str, max_connections: int = 10, timeout: float = 30.0):
        """
        初始化连接池
        
        Args:
            db_path: 数据库文件路径
            max_connections: 最大连接数
            timeout: 连接超时时间（秒）
        """
        self.db_path = db_path
        self.max_connections = max_connections
        self.timeout = timeout
        
        self._pool: List[sqlite3.Connection] = []
        self._used_connections: set = set()
        self._lock = threading.RLock()
        self._condition = threading.Condition(self._lock)
        
        # 连接统计
        self._stats = {
            'total_created': 0,
            'total_acquired': 0,
            'total_released': 0,
            'current_active': 0,
            'peak_usage': 0
        }
        
        self.logger = LogManager.setup_logger(
            'ConnectionPool',
            'logs/persistence.log'
        )
    
    def get_connection(self) -> sqlite3.Connection:
        """
        获取数据库连接
        
        Returns:
            数据库连接对象
            
        Raises:
            DatabaseError: 获取连接失败时抛出
        """
        with self._condition:
            start_time = time.time()
            
            while True:
                # 尝试从池中获取空闲连接
                if self._pool:
                    conn = self._pool.pop()
                    self._used_connections.add(conn)
                    self._stats['total_acquired'] += 1
                    self._stats['current_active'] += 1
                    self._stats['peak_usage'] = max(
                        self._stats['peak_usage'], 
                        self._stats['current_active']
                    )
                    return conn
                
                # 如果可以创建新连接
                if len(self._used_connections) < self.max_connections:
                    conn = self._create_connection()
                    self._used_connections.add(conn)
                    self._stats['total_created'] += 1
                    self._stats['total_acquired'] += 1
                    self._stats['current_active'] += 1
                    self._stats['peak_usage'] = max(
                        self._stats['peak_usage'], 
                        self._stats['current_active']
                    )
                    return conn
                
                # 等待连接释放
                if time.time() - start_time > self.timeout:
                    raise DatabaseError(
                        f"获取数据库连接超时: {self.timeout}秒",
                        db_path=self.db_path,
                        operation="get_connection"
                    )
                
                self._condition.wait(0.1)  # 等待100ms
    
    def release_connection(self, conn: sqlite3.Connection) -> None:
        """
        释放数据库连接
        
        Args:
            conn: 要释放的连接
        """
        with self._condition:
            if conn in self._used_connections:
                self._used_connections.remove(conn)
                
                # 检查连接是否仍然有效
                if self._is_connection_valid(conn):
                    self._pool.append(conn)
                else:
                    # 连接无效，关闭它
                    try:
                        conn.close()
                    except Exception:
                        pass
                
                self._stats['total_released'] += 1
                self._stats['current_active'] -= 1
                self._condition.notify()
    
    def close_all(self) -> None:
        """关闭所有连接"""
        with self._condition:
            # 关闭池中的连接
            for conn in self._pool:
                try:
                    conn.close()
                except Exception:
                    pass
            self._pool.clear()
            
            # 关闭使用中的连接
            for conn in list(self._used_connections):
                try:
                    conn.close()
                except Exception:
                    pass
            self._used_connections.clear()
            
            self.logger.info("所有数据库连接已关闭")
    
    def get_stats(self) -> Dict[str, Any]:
        """获取连接池统计信息"""
        with self._lock:
            return {
                **self._stats,
                'pool_size': len(self._pool),
                'active_connections': len(self._used_connections),
                'max_connections': self.max_connections
            }
    
    def _create_connection(self) -> sqlite3.Connection:
        """创建新的数据库连接"""
        try:
            conn = sqlite3.connect(
                self.db_path,
                check_same_thread=False,
                timeout=self.timeout
            )
            
            # 优化连接设置
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA cache_size=10000")
            conn.execute("PRAGMA temp_store=MEMORY")
            conn.execute("PRAGMA mmap_size=268435456")  # 256MB
            
            return conn
            
        except sqlite3.Error as e:
            raise DatabaseError(
                f"创建数据库连接失败: {str(e)}",
                db_path=self.db_path,
                operation="create_connection",
                sql_error=str(e)
            )
    
    def _is_connection_valid(self, conn: sqlite3.Connection) -> bool:
        """检查连接是否有效"""
        try:
            conn.execute("SELECT 1")
            return True
        except Exception:
            return False
    
    @contextmanager
    def get_connection_context(self):
        """连接上下文管理器"""
        conn = self.get_connection()
        try:
            yield conn
        finally:
            self.release_connection(conn)


class QueryCache:
    """查询结果缓存"""
    
    def __init__(self, max_size: int = 1000, ttl: float = 300.0):
        """
        初始化查询缓存
        
        Args:
            max_size: 最大缓存条目数
            ttl: 缓存生存时间（秒）
        """
        self.max_size = max_size
        self.ttl = ttl
        
        self._cache: OrderedDict[str, QueryCacheEntry] = OrderedDict()
        self._lock = threading.RLock()
        
        # 缓存统计
        self._stats = {
            'hits': 0,
            'misses': 0,
            'evictions': 0,
            'expired': 0
        }
        
        self.logger = LogManager.setup_logger(
            'QueryCache',
            'logs/persistence.log'
        )
    
    def get(self, query_key: str) -> Optional[Any]:
        """
        获取缓存结果
        
        Args:
            query_key: 查询键
            
        Returns:
            缓存的结果，如果不存在或过期则返回None
        """
        with self._lock:
            if query_key not in self._cache:
                self._stats['misses'] += 1
                return None
            
            entry = self._cache[query_key]
            current_time = time.time()
            
            # 检查是否过期
            if current_time - entry.timestamp > self.ttl:
                del self._cache[query_key]
                self._stats['expired'] += 1
                self._stats['misses'] += 1
                return None
            
            # 更新访问信息
            entry.access_count += 1
            entry.last_access = current_time
            
            # 移动到末尾（LRU）
            self._cache.move_to_end(query_key)
            
            self._stats['hits'] += 1
            return entry.result
    
    def put(self, query_key: str, result: Any) -> None:
        """
        缓存查询结果
        
        Args:
            query_key: 查询键
            result: 查询结果
        """
        with self._lock:
            current_time = time.time()
            
            # 如果已存在，更新
            if query_key in self._cache:
                entry = self._cache[query_key]
                entry.result = result
                entry.timestamp = current_time
                entry.last_access = current_time
                self._cache.move_to_end(query_key)
                return
            
            # 检查缓存大小限制
            if len(self._cache) >= self.max_size:
                # 移除最久未使用的条目
                oldest_key = next(iter(self._cache))
                del self._cache[oldest_key]
                self._stats['evictions'] += 1
            
            # 添加新条目
            entry = QueryCacheEntry(
                result=result,
                timestamp=current_time,
                access_count=1,
                last_access=current_time
            )
            self._cache[query_key] = entry
    
    def clear(self) -> None:
        """清空缓存"""
        with self._lock:
            self._cache.clear()
            self.logger.info("查询缓存已清空")
    
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息"""
        with self._lock:
            total_requests = self._stats['hits'] + self._stats['misses']
            hit_rate = self._stats['hits'] / total_requests if total_requests > 0 else 0.0
            
            return {
                **self._stats,
                'total_requests': total_requests,
                'hit_rate': hit_rate,
                'cache_size': len(self._cache),
                'max_size': self.max_size
            }
    
    def cleanup_expired(self) -> int:
        """清理过期条目"""
        with self._lock:
            current_time = time.time()
            expired_keys = []
            
            for key, entry in self._cache.items():
                if current_time - entry.timestamp > self.ttl:
                    expired_keys.append(key)
            
            for key in expired_keys:
                del self._cache[key]
                self._stats['expired'] += 1
            
            return len(expired_keys)


class DatabaseOptimizer:
    """
    数据库优化器
    
    提供数据库性能优化功能，包括连接池管理、索引优化和查询缓存。
    
    需求映射:
    - 需求 3.1: 为常用查询字段创建适当的索引
    - 需求 3.2: 使用查询优化策略
    - 需求 3.3: 实现连接池管理以减少连接开销
    
    Attributes:
        db_path: 数据库文件路径
        connection_pool: 数据库连接池
        query_cache: 查询结果缓存
        logger: 日志记录器
    """
    
    def __init__(self, 
                 db_path: str,
                 max_connections: int = 10,
                 cache_size: int = 1000,
                 cache_ttl: float = 300.0):
        """
        初始化数据库优化器
        
        Args:
            db_path: 数据库文件路径
            max_connections: 最大连接数
            cache_size: 查询缓存大小
            cache_ttl: 缓存生存时间（秒）
        """
        self.db_path = db_path
        
        # 初始化连接池
        self.connection_pool = ConnectionPool(
            db_path=db_path,
            max_connections=max_connections
        )
        
        # 初始化查询缓存
        self.query_cache = QueryCache(
            max_size=cache_size,
            ttl=cache_ttl
        )
        
        self.logger = LogManager.setup_logger(
            'DatabaseOptimizer',
            'logs/persistence.log'
        )
        
        # 性能统计
        self._performance_stats = {
            'total_queries': 0,
            'cached_queries': 0,
            'optimized_queries': 0,
            'index_hits': 0,
            'total_query_time': 0.0
        }
        self._stats_lock = threading.Lock()
    
    def initialize(self) -> None:
        """
        初始化数据库优化器
        
        创建索引、优化数据库设置等。
        """
        try:
            with self.connection_pool.get_connection_context() as conn:
                self._create_indexes(conn)
                self._optimize_database_settings(conn)
                self._analyze_database(conn)
            
            self.logger.info("数据库优化器初始化完成")
            
        except Exception as e:
            error_msg = f"数据库优化器初始化失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseError(
                error_msg,
                db_path=self.db_path,
                operation="initialize"
            )
    
    def execute_query(self, 
                     sql: str, 
                     params: Tuple = (), 
                     use_cache: bool = True,
                     cache_key: Optional[str] = None) -> List[Tuple]:
        """
        执行查询（支持缓存）
        
        Args:
            sql: SQL查询语句
            params: 查询参数
            use_cache: 是否使用缓存
            cache_key: 自定义缓存键
            
        Returns:
            查询结果列表
            
        Raises:
            DatabaseError: 查询执行失败时抛出
        """
        # 生成缓存键
        if use_cache:
            if cache_key is None:
                cache_key = self._generate_cache_key(sql, params)
            
            # 尝试从缓存获取结果
            cached_result = self.query_cache.get(cache_key)
            if cached_result is not None:
                with self._stats_lock:
                    self._performance_stats['cached_queries'] += 1
                return cached_result
        
        # 执行查询
        start_time = time.time()
        
        try:
            with self.connection_pool.get_connection_context() as conn:
                cursor = conn.cursor()
                cursor.execute(sql, params)
                result = cursor.fetchall()
                
                # 记录性能统计
                query_time = time.time() - start_time
                with self._stats_lock:
                    self._performance_stats['total_queries'] += 1
                    self._performance_stats['total_query_time'] += query_time
                
                # 缓存结果
                if use_cache:
                    self.query_cache.put(cache_key, result)
                
                return result
                
        except sqlite3.Error as e:
            error_msg = f"查询执行失败: {str(e)}"
            self.logger.error(f"{error_msg}, SQL: {sql}")
            raise DatabaseError(
                error_msg,
                db_path=self.db_path,
                operation="execute_query",
                sql_error=str(e)
            )
    
    def execute_optimized_query(self, 
                               query_name: str,
                               params: Dict[str, Any]) -> List[Tuple]:
        """
        执行预优化的查询
        
        Args:
            query_name: 查询名称
            params: 查询参数
            
        Returns:
            查询结果列表
        """
        optimized_sql = self._get_optimized_query(query_name, params)
        
        if optimized_sql:
            with self._stats_lock:
                self._performance_stats['optimized_queries'] += 1
            
            return self.execute_query(
                optimized_sql['sql'],
                optimized_sql['params'],
                use_cache=optimized_sql.get('use_cache', True),
                cache_key=optimized_sql.get('cache_key')
            )
        else:
            raise DatabaseError(
                f"未找到优化查询: {query_name}",
                db_path=self.db_path,
                operation="execute_optimized_query"
            )
    
    def get_connection_pool(self) -> ConnectionPool:
        """获取连接池实例"""
        return self.connection_pool
    
    def get_query_cache(self) -> QueryCache:
        """获取查询缓存实例"""
        return self.query_cache
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """获取性能统计信息"""
        with self._stats_lock:
            stats = self._performance_stats.copy()
        
        # 添加连接池和缓存统计
        stats.update({
            'connection_pool': self.connection_pool.get_stats(),
            'query_cache': self.query_cache.get_stats()
        })
        
        # 计算平均查询时间
        if stats['total_queries'] > 0:
            stats['average_query_time'] = stats['total_query_time'] / stats['total_queries']
        else:
            stats['average_query_time'] = 0.0
        
        return stats
    
    def cleanup_cache(self) -> None:
        """清理过期缓存"""
        expired_count = self.query_cache.cleanup_expired()
        if expired_count > 0:
            self.logger.info(f"清理了 {expired_count} 个过期缓存条目")
    
    def close(self) -> None:
        """关闭数据库优化器"""
        self.connection_pool.close_all()
        self.query_cache.clear()
        self.logger.info("数据库优化器已关闭")
    
    def _create_indexes(self, conn: sqlite3.Connection) -> None:
        """
        创建数据库索引
        
        实现需求 3.1: 为常用查询字段创建适当的索引。
        
        Args:
            conn: 数据库连接
        """
        indexes = [
            # 行为记录表索引
            ("idx_behavior_records_session_id", "behavior_records", "session_id"),
            ("idx_behavior_records_track_id", "behavior_records", "track_id"),
            ("idx_behavior_records_timestamp", "behavior_records", "timestamp"),
            ("idx_behavior_records_frame_id", "behavior_records", "frame_id"),
            ("idx_behavior_records_behavior_state", "behavior_records", "behavior_state"),
            ("idx_behavior_records_session_track", "behavior_records", "session_id, track_id"),
            
            # 检测结果表索引
            ("idx_detection_results_session_id", "detection_results", "session_id"),
            ("idx_detection_results_timestamp", "detection_results", "timestamp"),
            ("idx_detection_results_frame_id", "detection_results", "frame_id"),
            ("idx_detection_results_class_id", "detection_results", "class_id"),
            ("idx_detection_results_track_id", "detection_results", "track_id"),
            
            # 学生跟踪表索引
            ("idx_student_tracks_session_id", "student_tracks", "session_id"),
            ("idx_student_tracks_track_id", "student_tracks", "track_id"),
            
            # 统计数据表索引
            ("idx_statistics_session_id", "statistics", "session_id"),
            ("idx_statistics_track_id", "statistics", "track_id"),
            ("idx_statistics_behavior_state", "statistics", "behavior_state"),
            
            # 告警事件表索引
            ("idx_alert_events_session_id", "alert_events", "session_id"),
            ("idx_alert_events_timestamp", "alert_events", "timestamp"),
            ("idx_alert_events_track_id", "alert_events", "track_id"),
        ]
        
        cursor = conn.cursor()
        created_count = 0
        
        for index_name, table_name, columns in indexes:
            try:
                # 检查索引是否已存在
                cursor.execute("""
                    SELECT name FROM sqlite_master 
                    WHERE type='index' AND name=?
                """, (index_name,))
                
                if not cursor.fetchone():
                    # 创建索引
                    sql = f"CREATE INDEX IF NOT EXISTS {index_name} ON {table_name} ({columns})"
                    cursor.execute(sql)
                    created_count += 1
                    self.logger.debug(f"创建索引: {index_name}")
                    
            except sqlite3.Error as e:
                self.logger.warning(f"创建索引 {index_name} 失败: {str(e)}")
        
        conn.commit()
        self.logger.info(f"成功创建 {created_count} 个数据库索引")
    
    def _optimize_database_settings(self, conn: sqlite3.Connection) -> None:
        """
        优化数据库设置
        
        Args:
            conn: 数据库连接
        """
        optimizations = [
            "PRAGMA journal_mode=WAL",
            "PRAGMA synchronous=NORMAL",
            "PRAGMA cache_size=20000",
            "PRAGMA temp_store=MEMORY",
            "PRAGMA mmap_size=268435456",  # 256MB
            "PRAGMA page_size=4096",
            "PRAGMA auto_vacuum=INCREMENTAL",
        ]
        
        cursor = conn.cursor()
        
        for pragma in optimizations:
            try:
                cursor.execute(pragma)
                self.logger.debug(f"应用优化设置: {pragma}")
            except sqlite3.Error as e:
                self.logger.warning(f"应用优化设置失败 {pragma}: {str(e)}")
        
        conn.commit()
        self.logger.info("数据库优化设置已应用")
    
    def _analyze_database(self, conn: sqlite3.Connection) -> None:
        """
        分析数据库统计信息
        
        Args:
            conn: 数据库连接
        """
        try:
            cursor = conn.cursor()
            cursor.execute("ANALYZE")
            conn.commit()
            self.logger.info("数据库统计信息分析完成")
        except sqlite3.Error as e:
            self.logger.warning(f"数据库分析失败: {str(e)}")
    
    def _generate_cache_key(self, sql: str, params: Tuple) -> str:
        """
        生成查询缓存键
        
        Args:
            sql: SQL语句
            params: 查询参数
            
        Returns:
            缓存键字符串
        """
        # 组合SQL和参数
        cache_input = f"{sql}|{str(params)}"
        
        # 生成MD5哈希
        return hashlib.md5(cache_input.encode('utf-8')).hexdigest()
    
    def _get_optimized_query(self, query_name: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        获取预优化的查询
        
        实现需求 3.2: 使用查询优化策略。
        
        Args:
            query_name: 查询名称
            params: 查询参数
            
        Returns:
            优化后的查询字典，包含sql、params等
        """
        optimized_queries = {
            # 获取会话行为统计
            'session_behavior_stats': {
                'sql': """
                    SELECT 
                        behavior_state,
                        COUNT(*) as count,
                        AVG(bbox_x2 - bbox_x1) as avg_width,
                        AVG(bbox_y2 - bbox_y1) as avg_height
                    FROM behavior_records 
                    WHERE session_id = ? 
                    GROUP BY behavior_state
                    ORDER BY count DESC
                """,
                'params': (params.get('session_id'),),
                'use_cache': True
            },
            
            # 获取学生跟踪时间线
            'student_timeline': {
                'sql': """
                    SELECT 
                        timestamp,
                        behavior_state,
                        bbox_x1, bbox_y1, bbox_x2, bbox_y2
                    FROM behavior_records 
                    WHERE session_id = ? AND track_id = ?
                    ORDER BY timestamp ASC
                """,
                'params': (params.get('session_id'), params.get('track_id')),
                'use_cache': True
            },
            
            # 获取时间段内的行为分布
            'behavior_distribution': {
                'sql': """
                    SELECT 
                        behavior_state,
                        COUNT(*) as count,
                        MIN(timestamp) as first_occurrence,
                        MAX(timestamp) as last_occurrence
                    FROM behavior_records 
                    WHERE session_id = ? 
                        AND timestamp BETWEEN ? AND ?
                    GROUP BY behavior_state
                """,
                'params': (
                    params.get('session_id'),
                    params.get('start_time'),
                    params.get('end_time')
                ),
                'use_cache': True
            },
            
            # 获取活跃学生列表
            'active_students': {
                'sql': """
                    SELECT 
                        track_id,
                        COUNT(*) as record_count,
                        MIN(timestamp) as first_seen,
                        MAX(timestamp) as last_seen,
                        MAX(timestamp) - MIN(timestamp) as duration
                    FROM behavior_records 
                    WHERE session_id = ?
                    GROUP BY track_id
                    HAVING record_count >= ?
                    ORDER BY duration DESC
                """,
                'params': (
                    params.get('session_id'),
                    params.get('min_records', 10)
                ),
                'use_cache': True
            }
        }
        
        return optimized_queries.get(query_name)