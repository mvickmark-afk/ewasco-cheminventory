"""
MTIS Trade Journal

Per MTIS requirements: self-improving system that learns from trade outcomes.
Records all signals, outcomes, and enables performance analysis by strategy,
timeframe, market condition, etc.
"""

import json
import os
import sqlite3
from typing import Dict, List, Optional, Any
from datetime import datetime


class TradeJournal:
    """SQLite-backed trade journal for MTIS."""
    
    def __init__(self, db_path: str = "mtis_journal.db"):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize the database and create tables."""
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                instrument TEXT NOT NULL,
                direction TEXT NOT NULL,
                entry_price REAL,
                stop_loss REAL,
                take_profit_1 REAL,
                take_profit_2 REAL,
                take_profit_3 REAL,
                signal_status TEXT,
                signal_timestamp TEXT,
                pnl REAL,
                exit_reason TEXT,
                quality_score INTEGER,
                timeframe TEXT,
                higher_timeframe_trend TEXT,
                market_structure TEXT,
                candle_confirmation TEXT,
                indicator_confirmation TEXT
            )
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_instrument ON trades(instrument)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_direction ON trades(direction)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp ON trades(timestamp)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_signal_status ON trades(signal_status)
        """)
        
        conn.commit()
        conn.close()
    
    def record_trade(self, trade_data: Dict):
        """Record a trade outcome in the journal."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Format timestamp
        timestamp = datetime.utcnow().isoformat()
        
        cursor.execute("""
            INSERT INTO trades 
            (timestamp, instrument, direction, entry_price, stop_loss, 
             take_profit_1, take_profit_2, take_profit_3, signal_status,
             signal_timestamp, pnl, exit_reason, quality_score, 
             timeframe, higher_timeframe_trend, market_structure,
             candle_confirmation, indicator_confirmation)
            VALUES
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            timestamp,
            trade_data.get("instrument", ""),
            trade_data.get("direction", ""),
            trade_data.get("entry_price"),
            trade_data.get("stop_loss"),
            trade_data.get("take_profit_1"),
            trade_data.get("take_profit_2"),
            trade_data.get("take_profit_3"),
            trade_data.get("signal_status", "UNKNOWN"),
            trade_data.get("signal_timestamp", timestamp),
            trade_data.get("pnl"),
            trade_data.get("exit_reason", "UNKNOWN"),
            trade_data.get("quality_score", 0),
            trade_data.get("timeframe", "M5"),
            trade_data.get("higher_timeframe_trend", "unknown"),
            trade_data.get("market_structure", ""),
            trade_data.get("candle_confirmation", ""),
            trade_data.get("indicator_confirmation", "")
        ))
        
        conn.commit()
        conn.close()
    
    def get_trades(self, 
                   instrument: Optional[str] = None,
                   direction: Optional[str] = None,
                   start_date: Optional[str] = None,
                   end_date: Optional[str] = None,
                   min_quality: Optional[int] = None) -> List[Dict]:
        """Retrieve trades with optional filtering."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        query = "SELECT * FROM trades WHERE 1=1"
        params = []
        
        if instrument:
            query += " AND instrument = ?"
            params.append(instrument)
        
        if direction:
            query += " AND direction = ?"
            params.append(direction)
        
        if start_date:
            query += " AND timestamp >= ?"
            params.append(start_date)
        
        if end_date:
            query += " AND timestamp <= ?"
            params.append(end_date)
        
        if min_quality is not None:
            query += " AND quality_score >= ?"
            params.append(min_quality)
        
        query += " ORDER BY timestamp DESC"
        
        cursor.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        result = []
        
        for row in cursor.fetchall():
            trade_dict = dict(zip(columns, row))
            result.append(trade_dict)
        
        conn.close()
        return result
    
    def get_stats_by_strategy(self, instrument: Optional[str] = None) -> Dict:
        """Get performance statistics grouped by strategy/signal type."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        base_query = """
            SELECT signal_status, 
                   COUNT(*) as total,
                   SUM(CASE WHEN pnl > 0 THEN 1 ELSE 0 END) as winners,
                   SUM(CASE WHEN pnl < 0 THEN 1 ELSE 0 END) as losers,
                   AVG(quality_score) as avg_quality,
                   AVG(pnl) as avg_pnl,
                   SUM(pnl) as total_pnl
            FROM trades 
        """
        
        params = []
        if instrument:
            base_query += " WHERE instrument = ?"
            params.append(instrument)
        
        base_query += " GROUP BY signal_status"
        
        cursor.execute(base_query, params)
        rows = cursor.fetchall()
        
        result = {}
        for row in rows:
            signal_status = row[0]
            result[signal_status] = {
                "total": row[1],
                "win_rate": row[1] > 0 and row[2] / row[1] or 0,
                "winners": row[2],
                "losers": row[3],
                "avg_quality": row[4] or 0,
                "avg_pnl": row[5] or 0,
                "total_pnl": row[6] or 0
            }
        
        conn.close()
        return result
    
    def get_quality_distribution(self) -> Dict:
        """Get distribution of trade quality scores."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT quality_score, COUNT(*) 
            FROM trades 
            WHERE quality_score IS NOT NULL
            GROUP BY quality_score 
            ORDER BY quality_score
        """)
        
        result = cursor.fetchall()
        conn.close()
        return {str(r[0]): r[1] for r in result}
    
    def get_invalidation_analysis(self, instrument: Optional[str] = None) -> Dict:
        """Analyze why trades were invalidated or failed."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        base_query = """
            SELECT pnl, quality_score, exit_reason, indicator_confirmation, 
                   market_structure, candle_confirmation
            FROM trades 
        """
        params = []
        
        if instrument:
            base_query += " WHERE instrument = ?"
            params.append(instrument)
        
        base_query += " WHERE signal_status = 'INVALIDATED'"
        
        cursor.execute(base_query, params)
        rows = cursor.fetchall()
        
        analysis = {
            "total_invalidated": len(rows),
            "common_exit_reasons": {},
            "avg_quality_invalidated": 0,
            "common_indicators": {},
            "common_structures": {}
        }
        
        if rows:
            # Exit reason analysis
            for row in rows:
                reason = row[2] or "unknown"
                analysis["common_exit_reasons"][reason] = analysis["common_exit_reasons"].get(reason, 0) + 1
            
            # Average quality
            qualities = [row[1] for row in rows if row[1] is not None]
            analysis["avg_quality_invalidated"] = sum(qualities) / len(qualities) if qualities else 0
            
            # Indicator patterns
            for row in rows:
                ind = row[3] or "none"
                analysis["common_indicators"][ind] = analysis["common_indicators"].get(ind, 0) + 1
            
            # Market structure
            for row in rows:
                structure = row[4] or "none"
                analysis["common_structures"][structure] = analysis["common_structures"].get(structure, 0) + 1
        
        conn.close()
        return analysis