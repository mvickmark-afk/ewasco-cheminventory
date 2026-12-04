"""MT5 Integration for MTIS"""
import logging
import sys
import os

_deriv_mtis = r"C:\Users\hp\OneDrive\Documents\deriv-mtis"
if _deriv_mtis not in sys.path:
    sys.path.insert(0, _deriv_mtis)

import importlib.util
spec = importlib.util.spec_from_file_location(
    "deriv_mtis.data.deriv_client",
    os.path.join(_deriv_mtis, "data", "deriv_client.py")
)
deriv_client_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deriv_client_module)

from data.deriv_client import SYNTHETIC_INDEX_SPECS
from analysis.technical_indicators import TechnicalIndicators
from journal.trade_journal import TradeJournal
import MetaTrader5 as mt5

logging.basicConfig(level=logging.INFO, format="%(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("MTIS.MT5")


class MT5Connection:
    """Handles MT5 terminal connection and market data."""
    
    def __init__(self, login=None, password=None, terminal_path=r"C:\Program Files\MetaTrader 5\terminal64.exe"):
        self.login = login
        self.password = password
        self.terminal_path = terminal_path
        self.connected = False
        self.mt5 = None
        self.account_info = None
        self.symbols_info = {}
    
    def connect(self):
        """Connect to MT5 terminal."""
        try:
            self.mt5 = __import__("MetaTrader5")
            result = self.mt5.initialize()
            if not result:
                error = self.mt5.last_error()
                if self.login and self.password:
                    login_result = self.mt5.login(self.login, self.password)
                    if not login_result:
                        return False
                else:
                    return False
            
            self.account_info = self.mt5.account_info()
            if self.account_info:
                self.connected = True
                logger.info(f"Connected to MT5 account {self.account_info.login}")
                self._refresh_symbols()
                return True
            return False
        except Exception as e:
            logger.error(f"MT5 connection error: {e}")
            return False
    
    def _refresh_symbols(self):
        """Refresh symbols information."""
        try:
            all_symbols = self.mt5.symbols_get()
            if all_symbols:
                self.symbols_info = {}
                for symbol in all_symbols:
                    if "R_" in symbol.name or symbol.calc_mode == self.mt5.SYMBOL_CALC_MODE_CFD:
                        self.symbols_info[symbol.name] = {
                            "point": symbol.point,
                            "trade_mode": symbol.trade_mode,
                            "calc_mode": symbol.calc_mode,
                            "description": symbol.description,
                            "digits": symbol.digits,
                            "swap_long": symbol.swap_long,
                            "swap_short": symbol.swap_short,
                            "swap_mode": symbol.swap_mode,
                        }
                logger.info(f"Loaded {len(self.symbols_info)} symbols from MT5")
        except Exception as e:
            logger.error(f"Error refreshing symbols: {e}")
    
    def is_connected(self):
        return self.connected and self.mt5 is not None
    
    def get_price(self, symbol):
        """Get live price for a symbol."""
        if not self.is_connected():
            return None
        try:
            tick = self.mt5.symbol_info_tick(symbol)
            if tick:
                return {"bid": tick.bid, "ask": tick.ask, "last": tick.last}
        except Exception as e:
            logger.error(f"Error getting price for {symbol}: {e}")
            return None
    
    def get_symbol_info(self, symbol):
        """Get symbol specification."""
        if not self.is_connected():
            return None
        try:
            info = self.mt5.symbol_info(symbol)
            if info:
                return {
                    "point": info.point,
                    "trade_mode": info.trade_mode,
                    "calc_mode": info.calc_mode,
                    "description": info.description,
                    "digits": info.digits,
                    "swap_long": info.swap_long,
                    "swap_short": info.swap_short,
                    "swap_mode": info.swap_mode,
                    "volume_min": info.volume_min,
                    "volume_max": info.volume_max,
                    "volume_step": info.volume_step,
                }
        except Exception as e:
            logger.error(f"Error getting symbol info for {symbol}: {e}")
            return None
    
    def order_send(self, request):
        """Send order to MT5."""
        if not self.is_connected():
            return None
        try:
            self.mt5 = __import__("MetaTrader5")
            result = self.mt5.order_send(request)
            return {
                "retcode": result.retcode,
                "ticket": result.ticket,
                "volume": result.volume,
                "price": result.price,
                "stoploss": result.stoploss,
                "takeprofit": result.takeprofit,
            }
        except Exception as e:
            logger.error(f"Error sending order: {e}")
            return None


class MT5Bridge:
    """Bridge between MTIS and MT5 for CFD trading."""
    
    def __init__(self, mt5_conn, journal, risk_per_trade=0.02, max_daily_loss=0.05):
        self.mt5 = mt5_conn
        self.journal = journal
        self.risk_per_trade = risk_per_trade
        self.max_daily_loss = max_daily_loss
    
    def execute_signal(self, signal, symbol=None):
        """Execute a trading signal from MTIS."""
        if not self.mt5.is_connected():
            return {"status": "error", "message": "MT5 not connected"}
        
        if symbol is None:
            symbol = signal.get("instrument", "R_100")
        
        symbol_info = self.mt5.get_symbol_info(symbol)
        if not symbol_info:
            return {"status": "error", "message": f"Symbol {symbol} not found in MT5"}
        
        price_data = self.mt5.get_price(symbol)
        if not price_data:
            return {"status": "error", "message": f"No price data for {symbol}"}
        
        direction = signal.get("direction", "BUY")
        entry = signal.get("entry_price", 0)
        sl = signal.get("stop_loss", 0)
        tp1 = signal.get("take_profit_1", 0)
        
        account_balance = self.mt5.account_info.balance if self.mt5.account_info else 10000
        risk_amount = account_balance * self.risk_per_trade
        
        if direction == "BUY":
            sl_distance = abs(entry - sl) if entry and sl else 0
            lot_size = min(max(risk_amount / (sl_distance * 10), 0.01), 10.0)
        else:
            sl_distance = abs(entry - sl) if entry and sl else 0
            lot_size = min(max(risk_amount / (sl_distance * 10), 0.01), 10.0)
        
        import MetaTrader5 as mt5
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot_size,
            "type": mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL,
            "price": entry if entry else price_data["bid"] if direction == "BUY" else price_data["ask"],
            "sl": sl if sl else 0,
            "tp": tp1 if tp1 else 0,
            "deviation": 3,
            "magic": 0xABCD1234,
            "comment": "MTIS_Signal",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        result = self.mt5.order_send(request)
        
        order_result = {
            "status": "rejected" if result.retcode != mt5.TRADE_RETCODE_DONE else "executed",
            "retcode": result.retcode,
            "ticket": result.ticket,
            "symbol": symbol,
            "direction": direction,
            "volume": result.volume,
            "price": result.price,
            "sl": result.stoploss,
            "tp": result.takeprofit,
            "timestamp": __import__("datetime").datetime.now(),
        }
        
        if order_result["status"] == "executed":
            trade_record = {
                "instrument": symbol,
                "direction": direction,
                "entry_price": result.price,
                "stop_loss": result.stoploss,
                "take_profit_1": result.takeprofit,
                "signal_status": "EXECUTED",
                "pnl": 0,
                "exit_reason": "MT5_EXECUTION",
                "quality_score": 5,
            }
            self.journal.record_trade(trade_record)
        
        return order_result


# Test block
if __name__ == "__main__":
    print("=" * 60)
    print("MT5 INTEGRATION TEST")
    print("=" * 60)
    
    mt5_conn = MT5Connection()
    connected = mt5_conn.connect()
    print(f"MT5 connected: {connected}")
    
    if connected:
        price = mt5_conn.get_price("EURUSD")
        if price:
            print(f"EURUSD live price: bid={price['bid']:.5f}, ask={price['ask']:.5f}")
        info = mt5_conn.get_symbol_info("EURUSD")
        if info:
            print(f"EURUSD spec: trade_mode={info['trade_mode']}, calc_mode={info['calc_mode']}")
        
        journal = TradeJournal(db_path="mt5_test_journal.db")
        bridge = MT5Bridge(mt5_conn, journal)
        
        test_signal = {
            "instrument": "EURUSD",
            "direction": "BUY",
            "entry_price": price["bid"] if price else 1.0500,
            "stop_loss": 1.0400,
            "take_profit_1": 1.0600,
            "risk_to_reward": 2.0,
            "timeframe": "M5",
        }
        
        result = bridge.execute_signal(test_signal)
        print(f"Order result: retcode={result['retcode']}, ticket={result['ticket']}, status={result['status']}")
    else:
        print("MT5 not connected - running in demo mode")
        price = {"bid": 1.0500, "ask": 1.0505}
        test_signal = {
            "instrument": "R_100",
            "direction": "BUY",
            "entry_price": 1.0500,
            "stop_loss": 0.9800,
            "take_profit_1": 1.1000,
            "risk_to_reward": 2.0,
            "timeframe": "M5",
        }
        journal = TradeJournal(db_path="mt5_test_journal.db")
        bridge = MT5Bridge(mt5_conn, journal)
        result = bridge.execute_signal(test_signal)
        print(f"Demo order result: retcode={result['retcode']}, ticket={result['ticket']}, status={result['status']}")
    
    print("=" * 60)