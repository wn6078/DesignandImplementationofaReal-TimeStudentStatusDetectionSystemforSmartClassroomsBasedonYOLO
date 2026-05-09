# -*- coding: utf-8 -*-
"""
批量数据库操作器模块

提供高性能的批量数据库操作功能，包括批量插入、事务管理和性能监控。
实现需求 2.1, 2.2, 2.3, 2.4, 7.4 的数据库性能优化。
"""

import sqlite3
import time
import threading
from typing import List, Dict, Tuple, Optional, Any
from contextlib import contextmanager
from utils.exceptions import DatabaseError
from utils.log_manager import LogManager
from core.database_optimizer import DatabaseOptimizer


class BatchDatabaseOperator:
    """
    批量数据库操作器
    
    提供高性能的批量数据库操作，支持事务管理、性能监控和慢查询记录。
    集成数据库优化器以提供连接池管理和查询缓存功能。
    
    需求映射:
    - 需求 2.1: 使用批量插入操作
    - 需求 2.2: 使用executemany方法而非多次execute
    - 需求 2.3: 在单个事务中完成所有插入
    - 需求 2.4: 操作失败时回滚整个批量操作
    - 需求 7.4: 记录慢查询信息
    - 需求 3.3: 实现连接池管理以减少连接开销
    - 需求 3.4: 支持查询结果缓存
    
    Attributes:
        db_path: 数据库文件路径
        batch_size: 批量操作的默认大小
        slow_query_threshold: 慢查询阈值（秒）
        optimizer: 数据库优化器实例
        logger: 日志记录器
        _lock: 线程锁，确保线程安全
    """
    
    def __init__(self, 
                 db_path: str, 
                 batch_size: int = 100, 
                 slow_query_threshold: float = 1.0,
                 use_optimizer: bool = True,
                 max_connections: int = 10):
        """
        初始化批量数据库操作器
        
        Args:
            db_path: 数据库文件路径
            batch_size: 批量操作的默认大小，默认100
            slow_query_threshold: 慢查询阈值（秒），默认1.0秒
            use_optimizer: 是否使用数据库优化器，默认True
            max_connections: 最大连接数，默认10
        """
        self.db_path = db_path
        self.batch_size = batch_size
        self.slow_query_threshold = slow_query_threshold
        self.use_optimizer = use_optimizer
        
        # 初始化数据库优化器
        if use_optimizer:
            self.optimizer = DatabaseOptimizer(
                db_path=db_path,
                max_connections=max_connections,
                cache_size=1000,
                cache_ttl=300.0
            )
        else:
            self.optimizer = None
            self.connection: Optional[sqlite3.Connection] = None
        
        self.logger = LogManager.setup_logger(
            'BatchDatabaseOperator',
            'logs/persistence.log'
        )
        self._lock = threading.Lock()
        
        # 性能统计
        self._performance_stats = {
            'total_operations': 0,
            'total_records': 0,
            'total_time': 0.0,
            'slow_queries': 0,
            'failed_operations': 0,
            'cache_hits': 0,
            'cache_misses': 0
        }
    
    def connect(self) -> None:
        """
        连接数据库
        
        如果使用优化器，则初始化优化器；否则创建直接连接。
        
        Raises:
            DatabaseError: 数据库连接失败时抛出
        """
        try:
            with self._lock:
                if self.use_optimizer:
                    if self.optimizer:
                        self.optimizer.initialize()
                        # 创建必要的表
                        self._create_tables()
                        self.logger.info(f"数据库优化器已初始化: {self.db_path}")
                else:
                    if self.connection:
                        return
                    
                    self.connection = sqlite3.connect(
                        self.db_path,
                        check_same_thread=False,  # 允许多线程访问
                        timeout=30.0  # 30秒超时
                    )
                    
                    # 启用WAL模式以提升并发性能
                    self.connection.execute("PRAGMA journal_mode=WAL")
                    # 设置同步模式为NORMAL以平衡性能和安全性
                    self.connection.execute("PRAGMA synchronous=NORMAL")
                    # 增加缓存大小
                    self.connection.execute("PRAGMA cache_size=10000")
                    
                    # 创建必要的表
                    self._create_tables()
                    
                    self.logger.info(f"成功连接到数据库: {self.db_path}")
                
        except Exception as e:
            error_msg = f"数据库连接失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseError(
                error_msg,
                db_path=self.db_path,
                operation="connect",
                sql_error=str(e)
            )
    
    def _create_tables(self) -> None:
        """
        创建必要的数据库表
        """
        table_sql = """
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
                bbox_y2 REAL
            )
        """
        
        detection_table_sql = """
            CREATE TABLE IF NOT EXISTS detection_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                timestamp REAL,
                frame_id INTEGER,
                class_id INTEGER,
                class_name TEXT,
                confidence REAL,
                bbox_x1 REAL,
                bbox_y1 REAL,
                bbox_x2 REAL,
                bbox_y2 REAL,
                track_id INTEGER
            )
        """
        
        if self.use_optimizer and self.optimizer:
            # 使用优化器执行
            with self.optimizer.connection_pool.get_connection_context() as conn:
                conn.execute(table_sql)
                conn.execute(detection_table_sql)
                conn.commit()
        else:
            # 直接执行
            if self.connection:
                self.connection.execute(table_sql)
                self.connection.execute(detection_table_sql)
                self.connection.commit()
        
        self.logger.info("数据库表创建完成")
    
    def close(self) -> None:
        """
        关闭数据库连接
        """
        with self._lock:
            if self.use_optimizer and self.optimizer:
                self.optimizer.close()
                self.logger.info("数据库优化器已关闭")
            elif self.connection:
                self.connection.close()
                self.connection = None
                self.logger.info("数据库连接已关闭")
    
    @contextmanager
    def transaction(self):
        """
        事务上下文管理器
        
        确保批量操作在单个事务中执行，失败时自动回滚。
        实现需求 2.3 和 2.4。
        
        Yields:
            数据库游标对象或连接对象
            
        Raises:
            DatabaseError: 事务执行失败时抛出
        """
        if self.use_optimizer and self.optimizer:
            # 使用优化器的连接池
            with self.optimizer.connection_pool.get_connection_context() as conn:
                cursor = None
                try:
                    cursor = conn.cursor()
                    cursor.execute("BEGIN TRANSACTION")
                    yield cursor
                    conn.commit()
                    self.logger.debug("事务提交成功")
                    
                except Exception as e:
                    if cursor:
                        try:
                            conn.rollback()
                            self.logger.warning(f"事务回滚: {str(e)}")
                        except sqlite3.Error as rollback_error:
                            self.logger.error(f"事务回滚失败: {str(rollback_error)}")
                    
                    # 更新失败统计
                    self._performance_stats['failed_operations'] += 1
                    
                    raise DatabaseError(
                        f"事务执行失败: {str(e)}",
                        db_path=self.db_path,
                        operation="transaction",
                        sql_error=str(e)
                    )
                finally:
                    if cursor:
                        cursor.close()
        else:
            # 使用直接连接
            if not self.connection:
                raise DatabaseError("数据库未连接，请先调用 connect() 方法")
            
            cursor = None
            try:
                cursor = self.connection.cursor()
                cursor.execute("BEGIN TRANSACTION")
                yield cursor
                self.connection.commit()
                self.logger.debug("事务提交成功")
                
            except Exception as e:
                if cursor:
                    try:
                        self.connection.rollback()
                        self.logger.warning(f"事务回滚: {str(e)}")
                    except sqlite3.Error as rollback_error:
                        self.logger.error(f"事务回滚失败: {str(rollback_error)}")
                
                # 更新失败统计
                self._performance_stats['failed_operations'] += 1
                
                raise DatabaseError(
                    f"事务执行失败: {str(e)}",
                    db_path=self.db_path,
                    operation="transaction",
                    sql_error=str(e)
                )
            finally:
                if cursor:
                    cursor.close()
    
    def batch_insert_behavior_records(self, records: List[Dict[str, Any]]) -> int:
        """
        批量插入行为记录
        
        实现需求 2.1, 2.2, 2.3 的批量插入功能。
        
        Args:
            records: 行为记录列表，每条记录包含以下字段：
                - session_id: 会话ID
                - track_id: 跟踪ID
                - timestamp: 时间戳
                - frame_id: 帧ID
                - behavior_state: 行为状态
                - bbox_x1, bbox_y1, bbox_x2, bbox_y2: 边界框坐标
        
        Returns:
            成功插入的记录数量
            
        Raises:
            DatabaseError: 批量插入失败时抛出
        """
        if not records:
            return 0
        
        start_time = time.time()
        inserted_count = 0
        
        try:
            with self.transaction() as cursor:
                # 准备SQL语句
                sql = """
                    INSERT INTO behavior_records 
                    (session_id, track_id, timestamp, frame_id, behavior_state, 
                     bbox_x1, bbox_y1, bbox_x2, bbox_y2)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
                
                # 准备数据元组列表
                data_tuples = []
                for record in records:
                    data_tuples.append((
                        record['session_id'],
                        record['track_id'],
                        record['timestamp'],
                        record['frame_id'],
                        record['behavior_state'],
                        record['bbox_x1'],
                        record['bbox_y1'],
                        record['bbox_x2'],
                        record['bbox_y2']
                    ))
                
                # 使用executemany进行批量插入（需求 2.2）
                cursor.executemany(sql, data_tuples)
                inserted_count = cursor.rowcount
                
                # 记录性能统计
                execution_time = time.time() - start_time
                self._update_performance_stats(len(records), execution_time)
                
                # 检查是否为慢查询
                if execution_time > self.slow_query_threshold:
                    self._log_slow_query("batch_insert_behavior_records", execution_time, len(records))
                
                self.logger.info(f"成功批量插入 {inserted_count} 条行为记录，耗时 {execution_time:.3f}s")
                
        except Exception as e:
            error_msg = f"批量插入行为记录失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseError(
                error_msg,
                db_path=self.db_path,
                operation="batch_insert_behavior_records",
                sql_error=str(e)
            )
        
        return inserted_count
    
    def batch_insert_detections(self, detections: List[Dict[str, Any]]) -> int:
        """
        批量插入检测结果
        
        Args:
            detections: 检测结果列表，每条记录包含以下字段：
                - session_id: 会话ID
                - timestamp: 时间戳
                - frame_id: 帧ID
                - class_id: 类别ID
                - class_name: 类别名称
                - confidence: 置信度
                - bbox_x1, bbox_y1, bbox_x2, bbox_y2: 边界框坐标
                - track_id: 跟踪ID（可选）
        
        Returns:
            成功插入的记录数量
            
        Raises:
            DatabaseError: 批量插入失败时抛出
        """
        if not detections:
            return 0
        
        start_time = time.time()
        inserted_count = 0
        
        try:
            with self.transaction() as cursor:
                # 创建检测结果表（如果不存在）
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS detection_results (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT,
                        timestamp REAL,
                        frame_id INTEGER,
                        class_id INTEGER,
                        class_name TEXT,
                        confidence REAL,
                        bbox_x1 REAL,
                        bbox_y1 REAL,
                        bbox_x2 REAL,
                        bbox_y2 REAL,
                        track_id INTEGER
                    )
                """)
                
                # 准备SQL语句
                sql = """
                    INSERT INTO detection_results 
                    (session_id, timestamp, frame_id, class_id, class_name, confidence,
                     bbox_x1, bbox_y1, bbox_x2, bbox_y2, track_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
                
                # 准备数据元组列表
                data_tuples = []
                for detection in detections:
                    data_tuples.append((
                        detection['session_id'],
                        detection['timestamp'],
                        detection['frame_id'],
                        detection['class_id'],
                        detection['class_name'],
                        detection['confidence'],
                        detection['bbox_x1'],
                        detection['bbox_y1'],
                        detection['bbox_x2'],
                        detection['bbox_y2'],
                        detection.get('track_id')
                    ))
                
                # 使用executemany进行批量插入
                cursor.executemany(sql, data_tuples)
                inserted_count = cursor.rowcount
                
                # 记录性能统计
                execution_time = time.time() - start_time
                self._update_performance_stats(len(detections), execution_time)
                
                # 检查是否为慢查询
                if execution_time > self.slow_query_threshold:
                    self._log_slow_query("batch_insert_detections", execution_time, len(detections))
                
                self.logger.info(f"成功批量插入 {inserted_count} 条检测结果，耗时 {execution_time:.3f}s")
                
        except Exception as e:
            error_msg = f"批量插入检测结果失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseError(
                error_msg,
                db_path=self.db_path,
                operation="batch_insert_detections",
                sql_error=str(e)
            )
        
        return inserted_count
    
    def execute_batch(self, sql: str, data: List[Tuple], operation_name: str = "batch_operation") -> int:
        """
        执行通用批量操作
        
        Args:
            sql: SQL语句
            data: 数据元组列表
            operation_name: 操作名称，用于日志记录
        
        Returns:
            影响的行数
            
        Raises:
            DatabaseError: 批量操作失败时抛出
        """
        if not data:
            return 0
        
        start_time = time.time()
        affected_rows = 0
        
        try:
            with self.transaction() as cursor:
                cursor.executemany(sql, data)
                affected_rows = cursor.rowcount
                
                # 记录性能统计
                execution_time = time.time() - start_time
                self._update_performance_stats(len(data), execution_time)
                
                # 检查是否为慢查询
                if execution_time > self.slow_query_threshold:
                    self._log_slow_query(operation_name, execution_time, len(data))
                
                self.logger.info(f"成功执行批量操作 {operation_name}，处理 {affected_rows} 行，耗时 {execution_time:.3f}s")
                
        except Exception as e:
            error_msg = f"批量操作 {operation_name} 失败: {str(e)}"
            self.logger.error(error_msg)
            raise DatabaseError(
                error_msg,
                db_path=self.db_path,
                operation=operation_name,
                sql_error=str(e)
            )
        
        return affected_rows
    
    def execute_cached_query(self, 
                           sql: str, 
                           params: Tuple = (), 
                           cache_key: Optional[str] = None) -> List[Tuple]:
        """
        执行缓存查询
        
        实现需求 3.4: 支持查询结果缓存。
        
        Args:
            sql: SQL查询语句
            params: 查询参数
            cache_key: 自定义缓存键
            
        Returns:
            查询结果列表
            
        Raises:
            DatabaseError: 查询执行失败时抛出
        """
        if not self.use_optimizer or not self.optimizer:
            # 如果不使用优化器，直接执行查询
            return self._execute_direct_query(sql, params)
        
        start_time = time.time()
        
        try:
            result = self.optimizer.execute_query(
                sql=sql,
                params=params,
                use_cache=True,
                cache_key=cache_key
            )
            
            # 记录性能统计
            query_time = time.time() - start_time
            with self._lock:
                self._performance_stats['total_operations'] += 1
                self._performance_stats['total_time'] += query_time
                
                # 检查是否为缓存命中
                cache_stats = self.optimizer.query_cache.get_stats()
                if cache_stats['hits'] > self._performance_stats.get('last_cache_hits', 0):
                    self._performance_stats['cache_hits'] += 1
                else:
                    self._performance_stats['cache_misses'] += 1
                self._performance_stats['last_cache_hits'] = cache_stats['hits']
            
            # 检查是否为慢查询
            if query_time > self.slow_query_threshold:
                self._log_slow_query("cached_query", query_time, len(result))
            
            return result
            
        except Exception as e:
            error_msg = f"缓存查询执行失败: {str(e)}"
            self.logger.error(f"{error_msg}, SQL: {sql}")
            raise DatabaseError(
                error_msg,
                db_path=self.db_path,
                operation="execute_cached_query",
                sql_error=str(e)
            )
    
    def execute_optimized_query(self, 
                              query_name: str,
                              params: Dict[str, Any]) -> List[Tuple]:
        """
        执行预优化的查询
        
        实现需求 3.2: 使用查询优化策略。
        
        Args:
            query_name: 查询名称
            params: 查询参数
            
        Returns:
            查询结果列表
            
        Raises:
            DatabaseError: 查询执行失败时抛出
        """
        if not self.use_optimizer or not self.optimizer:
            raise DatabaseError(
                "优化查询需要启用数据库优化器",
                db_path=self.db_path,
                operation="execute_optimized_query"
            )
        
        start_time = time.time()
        
        try:
            result = self.optimizer.execute_optimized_query(query_name, params)
            
            # 记录性能统计
            query_time = time.time() - start_time
            with self._lock:
                self._performance_stats['total_operations'] += 1
                self._performance_stats['total_time'] += query_time
            
            # 检查是否为慢查询
            if query_time > self.slow_query_threshold:
                self._log_slow_query(f"optimized_query_{query_name}", query_time, len(result))
            
            return result
            
        except Exception as e:
            error_msg = f"优化查询执行失败: {str(e)}"
            self.logger.error(f"{error_msg}, Query: {query_name}")
            raise DatabaseError(
                error_msg,
                db_path=self.db_path,
                operation="execute_optimized_query",
                sql_error=str(e)
            )
    
    def get_session_behavior_stats(self, session_id: str) -> List[Tuple]:
        """
        获取会话行为统计（使用优化查询）
        
        Args:
            session_id: 会话ID
            
        Returns:
            行为统计结果列表
        """
        return self.execute_optimized_query(
            'session_behavior_stats',
            {'session_id': session_id}
        )
    
    def get_student_timeline(self, session_id: str, track_id: int) -> List[Tuple]:
        """
        获取学生时间线（使用优化查询）
        
        Args:
            session_id: 会话ID
            track_id: 跟踪ID
            
        Returns:
            时间线数据列表
        """
        return self.execute_optimized_query(
            'student_timeline',
            {'session_id': session_id, 'track_id': track_id}
        )
    
    def get_behavior_distribution(self, 
                                session_id: str, 
                                start_time: float, 
                                end_time: float) -> List[Tuple]:
        """
        获取行为分布（使用优化查询）
        
        Args:
            session_id: 会话ID
            start_time: 开始时间
            end_time: 结束时间
            
        Returns:
            行为分布数据列表
        """
        return self.execute_optimized_query(
            'behavior_distribution',
            {
                'session_id': session_id,
                'start_time': start_time,
                'end_time': end_time
            }
        )
    
    def get_active_students(self, session_id: str, min_records: int = 10) -> List[Tuple]:
        """
        获取活跃学生列表（使用优化查询）
        
        Args:
            session_id: 会话ID
            min_records: 最小记录数阈值
            
        Returns:
            活跃学生数据列表
        """
        return self.execute_optimized_query(
            'active_students',
            {'session_id': session_id, 'min_records': min_records}
        )
    
    def _execute_direct_query(self, sql: str, params: Tuple = ()) -> List[Tuple]:
        """
        直接执行查询（不使用优化器）
        
        Args:
            sql: SQL查询语句
            params: 查询参数
            
        Returns:
            查询结果列表
        """
        if not self.connection:
            raise DatabaseError("数据库未连接，请先调用 connect() 方法")
        
        start_time = time.time()
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(sql, params)
            result = cursor.fetchall()
            cursor.close()
            
            # 记录性能统计
            query_time = time.time() - start_time
            with self._lock:
                self._performance_stats['total_operations'] += 1
                self._performance_stats['total_time'] += query_time
            
            # 检查是否为慢查询
            if query_time > self.slow_query_threshold:
                self._log_slow_query("direct_query", query_time, len(result))
            
            return result
            
        except sqlite3.Error as e:
            error_msg = f"直接查询执行失败: {str(e)}"
            self.logger.error(f"{error_msg}, SQL: {sql}")
            raise DatabaseError(
                error_msg,
                db_path=self.db_path,
                operation="execute_direct_query",
                sql_error=str(e)
            )
    
    def _update_performance_stats(self, record_count: int, execution_time: float) -> None:
        """
        更新性能统计信息
        
        Args:
            record_count: 处理的记录数量
            execution_time: 执行时间（秒）
        """
        with self._lock:
            self._performance_stats['total_operations'] += 1
            self._performance_stats['total_records'] += record_count
            self._performance_stats['total_time'] += execution_time
    
    def _log_slow_query(self, operation_name: str, execution_time: float, record_count: int) -> None:
        """
        记录慢查询信息
        
        实现需求 7.4: 记录慢查询信息。
        
        Args:
            operation_name: 操作名称
            execution_time: 执行时间（秒）
            record_count: 处理的记录数量
        """
        with self._lock:
            self._performance_stats['slow_queries'] += 1
        
        self.logger.warning(
            f"慢查询检测 - 操作: {operation_name}, "
            f"耗时: {execution_time:.3f}s, "
            f"记录数: {record_count}, "
            f"平均每条: {execution_time/record_count*1000:.2f}ms"
        )
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """
        获取性能统计信息
        
        Returns:
            性能统计字典，包含以下信息：
            - total_operations: 总操作数
            - total_records: 总记录数
            - total_time: 总耗时
            - average_time_per_operation: 平均每次操作耗时
            - average_records_per_operation: 平均每次操作记录数
            - records_per_second: 每秒处理记录数
            - slow_queries: 慢查询数量
            - failed_operations: 失败操作数量
            - cache_hits: 缓存命中数
            - cache_misses: 缓存未命中数
            - optimizer_stats: 优化器统计信息（如果启用）
        """
        with self._lock:
            stats = self._performance_stats.copy()
        
        # 计算平均值
        if stats['total_operations'] > 0:
            stats['average_time_per_operation'] = stats['total_time'] / stats['total_operations']
            stats['average_records_per_operation'] = stats['total_records'] / stats['total_operations']
        else:
            stats['average_time_per_operation'] = 0.0
            stats['average_records_per_operation'] = 0.0
        
        if stats['total_time'] > 0:
            stats['records_per_second'] = stats['total_records'] / stats['total_time']
        else:
            stats['records_per_second'] = 0.0
        
        # 计算缓存命中率
        total_cache_requests = stats['cache_hits'] + stats['cache_misses']
        if total_cache_requests > 0:
            stats['cache_hit_rate'] = stats['cache_hits'] / total_cache_requests
        else:
            stats['cache_hit_rate'] = 0.0
        
        # 添加优化器统计信息
        if self.use_optimizer and self.optimizer:
            stats['optimizer_stats'] = self.optimizer.get_performance_stats()
        
        return stats
    
    def reset_performance_stats(self) -> None:
        """
        重置性能统计信息
        """
        with self._lock:
            self._performance_stats = {
                'total_operations': 0,
                'total_records': 0,
                'total_time': 0.0,
                'slow_queries': 0,
                'failed_operations': 0,
                'cache_hits': 0,
                'cache_misses': 0,
                'last_cache_hits': 0
            }
        
        # 重置优化器统计信息
        if self.use_optimizer and self.optimizer:
            # 清理缓存
            self.optimizer.cleanup_cache()
        
        self.logger.info("性能统计信息已重置")