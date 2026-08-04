import pandas as pd
import datetime
from pathlib import Path

my_symbols = ["510310.SH", "513100.SH", "159530.SZ", "159735.SZ", "159740.SZ", "159934.SZ", "513650.SH", "588000.SH"]


def _get_tf():
    """延迟创建 TickFlow 客户端，避免导入本模块时就触发初始化/网络请求"""
    from tickflow import TickFlow
    return TickFlow.free()


def download_data_for_date(start_date, end_date, data_dir="DATA"):
    """按天下载 my_symbols 的日线数据并写入 data_dir 下的每日 CSV"""
    tf = _get_tf()
    for date in pd.date_range(start=start_date, end=end_date):
        rows = []
        for symbol in sorted(my_symbols):
            df = tf.klines.get(symbol, period="1d", count=500, as_dataframe=True)
            df['trade_date'] = pd.to_datetime(df['trade_date'])
            target_row = df[df['trade_date'] == pd.to_datetime(date)]
            if not target_row.empty:
                close_price = target_row['close'].iloc[0]
                open_price = target_row['open'].iloc[0]
                high_price = target_row['high'].iloc[0]
                low_price = target_row['low'].iloc[0]
                volume = target_row['volume'].iloc[0]
                rows.append([symbol, close_price, open_price, high_price, low_price, volume])
            else:
                print(f"{symbol} 在 {date} 无数据 (可能当天休市或数据未包含)")
        if rows:
            df = pd.DataFrame(rows, columns=['symbol', 'price', 'open', 'high', 'low', 'volume'])
            out_path = Path(data_dir) / f'{pd.to_datetime(date).strftime("%Y-%m-%d")}.csv'
            df.to_csv(out_path, index=False, encoding='utf-8-sig')


def download_one_stock(symbol, start_date, end_date, output_dir):
    tf = _get_tf()
    start_dt = datetime.datetime.strptime(start_date, '%Y-%m-%d')
    end_dt = datetime.datetime.strptime(end_date, '%Y-%m-%d')
    
    start = int(start_dt.timestamp() * 1000)
    end = int(end_dt.timestamp() * 1000)
    df = tf.klines.get(
        symbol,
        period="1d",
        start_time=start,
        end_time=end,
        count=10000,
        as_dataframe=True
    )
    print(f"获取到 {len(df)} 根 K 线")
    print(df.tail())
    out_path = f"{output_dir}/{symbol}_{start_date}_to_{end_date}.csv"
    df.to_csv(out_path, index=False, encoding='utf-8-sig')
    return out_path


def download_all_stocks(symbols, start_date, end_date, output_dir="UNCLEANED"):
    """按股票循环下载整段历史（每只股票一次请求），返回生成的原始文件路径列表。

    tickflow 有请求频率限制，按股票循环比按天循环（每天每只股票各请求一次）
    请求次数更少，更适合批量拉取。
    """
    saved = []
    for symbol in symbols:
        path = download_one_stock(symbol, start_date, end_date, output_dir)
        saved.append(path)
    return saved

if __name__ == "__main__":
    download_data_for_date("2026-07-27", "2026-07-30")


# 示例: 下载单只股票完整历史到 UNCLEANED
# for symbol in ['510310.SH']:
#     download_one_stock(symbol, "2022-03-03", "2026-07-29", "UNCLEANED")
