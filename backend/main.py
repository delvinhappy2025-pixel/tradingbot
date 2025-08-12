# backend/main.py
import tkinter as tk
from tkinter import messagebox

def start_bot():
    messagebox.showinfo("Bot", "Trading bot started!")
   

from fastapi import FastAPI, Depends, HTTPException, Form
from pydantic import BaseModel, field_validator, ConfigDict
from typing import Dict, Any
import ccxt.async_support as ccxt
import pandas as pd
import asyncio
import pyotp
from datetime import datetime, timedelta
from dotenv import load_dotenv
import os

load_dotenv()
exchange = ccxt.mexc({
    'apiKey': 'YOUR_TEST_API_KEY',
    'secret': 'YOUR_TEST_SECRET_KEY',
    'enableRateLimit': True,
    'urls': {
        'api': 'https://api.mexc.com',  # یا URL مربوط به Sandbox
    }
})
import ccxt

exchange = ccxt.mexc({
    'apiKey': 'YOUR_API_KEY',
    'secret': 'YOUR_SECRET_KEY',
})
import redis
import os
from backend.indicators import calculate_rsi
from fastapi import FastAPI, HTTPException, Form
from fastapi.responses import JSONResponse

app = FastAPI()

# دیتابیس نمونه
items_db = {
    5: {"item_id": 5, "name": "Item 5"},
    123: {"item_id": 123, "name": "Item 123"},
}
users_db = {
    "test": "test123"
}


@app.get("/")
def read_root():
    return {"message": "Hello, world!"}

@app.get("/items/{item_id}")
def read_item(item_id: int):
    if item_id < 0:
        raise HTTPException(status_code=400, detail="Invalid item ID")
    if item_id not in items_db:
        raise HTTPException(status_code=404, detail="Item not found")
    return items_db[item_id]

@app.post("/items/")
def create_item(item: dict):
    new_id = max(items_db.keys(), default=0) + 1
    item["item_id"] = new_id
    items_db[new_id] = item
    return item

@app.post("/login")
def login(username: str = Form(...), password: str = Form(...)):
    if username not in users_db or users_db[username] != password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    # به جای پیام ساده، توکن JWT یا access_token برگشت بدید (برای تست فرضی)
    return {"access_token": "fake-token-for-test", "token_type": "bearer"}

from fastapi import Body

@app.post("/items/")
def create_item(item: dict = Body(...)):
    # اگر client خودش id نداد، خودکار بساز
    new_id = item.get("item_id") or (max(items_db.keys(), default=0) + 1)
    item["item_id"] = new_id
    items_db[new_id] = item
    return item

class Trade(BaseModel):
    symbol: str
    entry_price: float
    amount: float
    action: str
    timestamp: str
    nonce: str
    leverage: int = 1

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, v):
        if "/" in v or not v.isalnum():
            raise ValueError("Symbol must be alphanumeric and without slashes (e.g., BTCUSDT)")
        return v

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v):
        if v <= 0:
            raise ValueError("Amount must be positive")
        return v

    @field_validator("leverage")
    @classmethod
    def validate_leverage(cls, v):
        if not 1 <= v <= 5:
            raise ValueError("Leverage must be between 1 and 5")
        return v

    @field_validator("timestamp")
    @classmethod
    def validate_timestamp(cls, v):
        try:
            datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError("Timestamp must be in ISO 8601 format")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "symbol": "BTCUSDT",
                "entry_price": 50000,
                "amount": 0.1,
                "action": "buy",
                "timestamp": "2025-08-07T10:25:00Z",
                "nonce": "test_nonce",
                "leverage": 2
            }
        }
    )

class TradingModel:
    def __init__(self):
        self.model = None  # Placeholder for ML model

class ExchangeManager:
    def __init__(self, exchange_id: str):
        self.exchange_id = exchange_id
        self.exchange = getattr(ccxt, exchange_id)({
            'apiKey': os.getenv(f"{exchange_id.upper()}_API_KEY"),
            'secret': os.getenv(f"{exchange_id.upper()}_API_SECRET"),
            'enableRateLimit': True,
            'testnet': exchange_id == "binance"
        })

    async def fetch_ohlcv(self, symbol: str, timeframe: str = "1h", limit: int = 100) -> pd.DataFrame:
        """Fetch OHLCV data from exchange."""
        try:
            ohlcv = await self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            df = pd.DataFrame(ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"])
            return df
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    async def calculate_atr(self, symbol: str, period: int = 14) -> float:
        """Calculate Average True Range."""
        df = await self.fetch_ohlcv(symbol, limit=period + 1)
        if len(df) < period:
            raise ValueError("Not enough data for ATR calculation")
        high_low = df["high"] - df["low"]
        high_close = abs(df["high"] - df["close"].shift())
        low_close = abs(df["low"] - df["close"].shift())
        tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        atr = tr.rolling(window=period).mean().iloc[-1]
        if pd.isna(atr):
            raise ValueError("ATR calculation resulted in NaN")
        return atr

    async def calculate_position_size(self, symbol: str, risk: float = 0.01) -> float:
        """Calculate position size based on ATR."""
        atr = await self.calculate_atr(symbol)
        account_balance = 10000  # Example balance
        position_size = (account_balance * risk) / atr if atr > 0 else 0
        return position_size

    async def get_min_max_quantity(self, symbol: str) -> tuple:
        """Get minimum and maximum quantity for trading."""
        try:
            markets = await self.exchange.load_markets()
            market = markets[symbol]
            return market.get("limits", {}).get("amount", {}).get("min", 0.001), market.get("limits", {}).get("amount", {}).get("max", 100)
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    async def execute_order(self, symbol: str, side: str, amount: float, leverage: int = 1) -> Dict[str, Any]:
        """Execute a trade order."""
        try:
            await self.exchange.set_leverage(leverage, symbol)
            order = await self.exchange.create_order(symbol, "market", side, amount)
            return {"status": "success", "order": order}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    async def fetch_order_book(self, symbol: str) -> Dict[str, Any]:
        """Fetch order book for a symbol."""
        try:
            order_book = await self.exchange.fetch_order_book(symbol)
            return order_book
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    async def close(self):
        await self.exchange.close()

class Security:
    def __init__(self):
        self.failed_attempts: Dict[str, tuple] = {}
        self.secret = os.getenv("2FA_SECRET", pyotp.random_base32())

    def generate_nonce(self, user: str) -> str:
        return f"{user}_{int(datetime.now().timestamp())}"

    async def verify_otp(self, otp: str) -> bool:
        totp = pyotp.TOTP(self.secret)
        return totp.verify(otp)

    async def check_bruteforce(self, ip: str):
        attempts, last_attempt = self.failed_attempts.get(ip, (0, None))
        if attempts >= 5 and last_attempt and datetime.now() - last_attempt < timedelta(minutes=5):
            raise HTTPException(status_code=429, detail="Too many attempts")
        if not last_attempt or datetime.now() - last_attempt > timedelta(minutes=5):
            self.failed_attempts[ip] = (0, datetime.now())
        self.failed_attempts[ip] = (attempts + 1, datetime.now())

security = Security()

async def should_trade(symbol: str) -> Dict[str, Any]:
    """Generate trading signal."""
    manager = ExchangeManager("binance")
    df = await manager.fetch_ohlcv(symbol)
    rsi = calculate_rsi(df["close"])
    return {
        "signal": "buy" if rsi.iloc[-1] < 30 else "sell" if rsi.iloc[-1] > 70 else "hold",
        "indicators": {"rsi": rsi.iloc[-1]}
    }

@app.post("/login")
async def login(username: str = Form(...), password: str = Form(...)):
    await security.check_bruteforce("test_ip")
    return {"access_token": "test_token"}

@app.post("/trade")
async def trade(trade: Trade, otp: str = Depends(lambda: "123456")):
    if not await security.verify_otp(otp):
        raise HTTPException(status_code=401, detail="Invalid OTP")
    return {"status": "trade executed"}

@app.get("/top_pairs")
async def get_top_pairs():
    try:
        r = redis.Redis(host="redis", port=6379, db=0)
        pairs = r.get("top_pairs")
        return pairs if pairs else ["BTCUSDT", "ETHUSDT"]
    except redis.ConnectionError:
        return ["BTCUSDT", "ETHUSDT"]

@app.post("/backtest")
async def backtest(symbol: str = Form(...), interval: str = Form(...), periods: int = Form(...)):
    return {
        "sharpe_ratio": 1.5,
        "max_drawdown": 0.2,
        "win_rate": 0.6
    }

@app.get("/ws/market")
async def websocket_endpoint():
    pass  # WebSocket endpoint placeholder

root = tk.Tk()
root.title("MEXC Trading Bot")
start_button = tk.Button(root, text="Start Bot", command=start_bot)
start_button.pack()
root.mainloop()