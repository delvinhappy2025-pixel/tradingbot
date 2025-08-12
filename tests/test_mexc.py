import ccxt.async_support as ccxt
import asyncio
import os

async def test_mexc_connection():
    exchange = ccxt.mexc({
        'apiKey': os.getenv('MEXC_API_KEY'),
        'secret': os.getenv('MEXC_API_SECRET'),
        'enableRateLimit': True
    })
    try:
        balance = await exchange.fetch_balance()
        print("اتصال به MEXC موفق! موجودی:", balance['total'])
    except Exception as e:
        print("خطا در اتصال به MEXC:", str(e))
    finally:
        await exchange.close()

asyncio.run(test_mexc_connection())
import pytest
pytestmark = pytest.mark.asyncio
