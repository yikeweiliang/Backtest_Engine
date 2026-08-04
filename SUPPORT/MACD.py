from pathlib import Path
import numpy as np
import pandas as pd


def compute_macd_kdj(data_dir="DATA", symbols=None):
    """
    为 data_dir 下按日期命名的每日 CSV 计算并写回 MACD / KDJ 指标列。

    原脚本逻辑保持不变，仅把顶层执行逻辑封装为函数：

    - 依次读取每个交易日文件，对每个 symbol 单独维护 EMA / KDJ 状态
    - 计算并写回 EMA_12, EMA_26, EMA(EMA_12 - EMA_26)_9
    - 计算并写回 rsv, K, D, J
    - 覆盖保存回原文件

    Args:
        data_dir: 存放每日 CSV 的目录，默认 "DATA"
        symbols:  需要计算指标的股票代码列表，默认只计算 510310.SH
    """
    if symbols is None:
        symbols = ["510310.SH"]

    csv_files = sorted(Path(data_dir).glob("*.csv"))

    # 外层按股票循环，保证内存只占用单份
    for symbol in symbols:
        # 状态变量初始化为纯浮点数 (float)
        EMA_12_prev = None
        EMA_26_prev = None
        EMA_EMA_prev = None

        high_history = []
        low_history = []
        price_history = []
        K_prev = 50.0
        D_prev = 50.0

        point = 0

        # 依次处理每个文件（单文件流式处理，完全不占内存）
        for file in csv_files:
            df = pd.read_csv(file)
            mask = df["symbol"] == symbol

            # 1. 数据缺失检查
            if df.loc[mask].empty:
                if point == 0:
                    print(
                        f"日期: {pd.to_datetime(file.stem).strftime('%Y-%m-%d')}, "
                        f"股票: {symbol} 数据缺失，并且前面一直缺失。"
                    )
                else:
                    print(
                        f"日期: {pd.to_datetime(file.stem).strftime('%Y-%m-%d')}, "
                        f"股票: {symbol} 数据缺失，但前面有数据。"
                    )
                continue

            # 提取当天的标量数据 (加上 .values[0] 确保拿到的是纯 float，避免 Index 对齐 Bug)
            price_curr = float(df.loc[mask, "price"].values[0])
            high_curr = float(df.loc[mask, "high"].values[0])
            low_curr = float(df.loc[mask, "low"].values[0])

            # 2. 计算 MACD (EMA) 逻辑
            if point == 0:
                ema12_val = price_curr
                ema26_val = price_curr
                ema_ema_val = 0.0
            else:
                ema12_val = EMA_12_prev * (1 - 2 / 13) + price_curr * (2 / 13)
                ema26_val = EMA_26_prev * (1 - 2 / 27) + price_curr * (2 / 27)
                dif = ema12_val - ema26_val
                ema_ema_val = EMA_EMA_prev * (1 - 2 / 10) + dif * (2 / 10)

            # 更新 EMA 标量状态
            EMA_12_prev = ema12_val
            EMA_26_prev = ema26_val
            EMA_EMA_prev = ema_ema_val

            # 写回 EMA 指标到 DataFrame
            df.loc[mask, "EMA_12"] = ema12_val
            df.loc[mask, "EMA_26"] = ema26_val
            df.loc[mask, "EMA(EMA_12 - EMA_26)_9"] = ema_ema_val

            # 3. 计算 KDJ 逻辑
            if point >= 9:
                high_history.pop(0)
                low_history.pop(0)
                price_history.pop(0)

            high_history.append(high_curr)
            low_history.append(low_curr)
            price_history.append(price_curr)

            if point == 0:
                rsv_val = 50.0
                k_val = 50.0
                d_val = 50.0
                j_val = 50.0
            else:
                max_h = max(high_history)
                min_l = min(low_history)
                rsv_val = (
                    ((price_curr - min_l) / (max_h - min_l)) * 100
                    if max_h != min_l
                    else 50.0
                )

                k_val = (2 / 3) * K_prev + (1 / 3) * rsv_val
                d_val = (2 / 3) * D_prev + (1 / 3) * k_val
                j_val = 3 * k_val - 2 * d_val

                K_prev = k_val
                D_prev = d_val

            # 写回 KDJ 指标到 DataFrame
            df.loc[mask, "rsv"] = rsv_val
            df.loc[mask, "K"] = k_val
            df.loc[mask, "D"] = d_val
            df.loc[mask, "J"] = j_val

            # 保存修改后的文件
            df.to_csv(file, index=False)

            # 计数自增
            point += 1


if __name__ == "__main__":
    compute_macd_kdj()
