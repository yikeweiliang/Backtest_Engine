import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os
import sys

sys.path.append('BASE')

import backtest_ai as bc
import SUPPORT as sp


backtest = bc.Figuration()
backtest.help()
symbol = "513100.SH"

backtest.set_parameters(
    SYMBOLS=symbol,
    STD="2022-05-20",
    EDD="2026-07-24",
    INITIAL_CASH=20000,
    path_DATA="DATA",
    path_OUTPUT=f"OUTPUT")

log_df1 = backtest.method_1()
log_df2 = backtest.method_2()
log_df3 = backtest.method_3()
log_df4 = backtest.method_4()
log_df5 = backtest.method_5()
log_df6 = backtest.method_6()
log_df7 = backtest.method_7()
log_df8 = backtest.method_8()
log_df9 = backtest.method_9()
backtest.__figure__([log_df1, log_df2, log_df3, log_df4, log_df5, log_df6, log_df7, log_df8, log_df9], ['Base', 'Macd-kdj', 'Macd-cross', '5-20-cross', 'Turtle', 'counter', 'Bollinger', 'ER-turtle', 'GK-Skew'])
backtest.__comparison__([log_df1, log_df2, log_df3, log_df4, log_df5, log_df6, log_df7, log_df8, log_df9], ['Base', 'Macd-kdj', 'Macd-cross', '5-20-cross', 'Turtle', 'counter', 'Bollinger', 'ER-turtle', 'GK-Skew'], symbol)

