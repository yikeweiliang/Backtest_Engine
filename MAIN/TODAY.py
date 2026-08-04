import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os
import sys

sys.path.append('BASE')

import backtest_ai as bc
import SUPPORT as sp


def load_tail_history(self, symbol):
    """
    从数据文件夹中读取最后20个文件，提取指定symbol的数据行
    
    Args:
        symbol: 股票代码
        
    Returns:
        history_df_list: 包含(date_str, df_row)的列表
    """
    history_df_list = []
    
    all_files = sorted([f for f in os.listdir(self.path_DATA) if f.endswith('.csv')])
    tail_files = all_files[-20:] if len(all_files) >= 20 else all_files
    
    for file_name in tail_files:
        file_path = os.path.join(self.path_DATA, file_name)
        df = pd.read_csv(file_path)
        mask = df['symbol'] == symbol
        if mask.any():
            date_str = file_name.replace('.csv', '')
            history_df_list.append((date_str, df.loc[mask]))
        else:
            print(f"警告: {file_name} 中未找到 symbol: {symbol}")
    
    print(f"成功加载 {len(history_df_list)} 个交易日的历史数据")

    df = load_tail_history("513100.SH")

    print("max_value:", max([h[1]['high'].values[0] for h in df]))
    print("min_value:", min([h[1]['low'].values[0] for h in df]))
    return 0

