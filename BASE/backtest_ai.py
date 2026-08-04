import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os

'''
单标的优化回测引擎：
1. 统一撮合执行逻辑（T+1 日全仓买卖 + 手续费扣除）
2. 统一日志输出、回撤图绘制、绩效评估（夏普/年化/回撤）
3. 新增策略只需编写具体的信号生成逻辑（Signal Generation Only）
4. 根据海龟突破策略，提供 Trade_turtle 方法，可用于实时交易信号生成
'''

class Figuration:
    path_DATA = "DATA"
    path_OUTPUT = "OUTPUT"
    STD = '2025-03-03'
    EDD = '2026-07-20'
    INITIAL_CASH = 20000
    SYMBOLS = '513100.SH'
    FEE_RATE = 0.005

    def __init__(self):
        self.path_DATA = Figuration.path_DATA
        self.path_OUTPUT = Figuration.path_OUTPUT
        self.STD = Figuration.STD
        self.EDD = Figuration.EDD
        self.INITIAL_CASH = Figuration.INITIAL_CASH
        self.SYMBOLS = Figuration.SYMBOLS
    def help(self):
        print("该模块支持单只股票的回测，有以下需要设置的参数：")
        print("  - 数据存放路径 (path_DATA)")
        print("  - 回测输出路径 (path_OUTPUT)")
        print("  - 回测开始日期 (STD)")
        print("  - 回测结束日期 (EDD)")
        print("  - 初始资金 (INITIAL_CASH)")
        print("  - 回测股票 (SYMBOLS)")
        print("该模块拥有以下方法：")
        print("  - set_parameters: 设置回测参数，你需要传入 path_DATA, path_OUTPUT, STD, EDD, INITIAL_CASH, SYMBOLS")
        print("  - evaluation: 评估回测结果，你需要传入回测结果的 DataFrame")
        print("  - run_backtest: 运行回测，你需要传入一个信号生成器函数，该函数接受 (i, date_str, history, symbol) 四个参数，返回 1（买入）、-1（卖出）或 0（无操作）")
        print("  - method_1 ~ method_9: 内置的九种策略回测方法")
        print("  - Trade_turtle: 根据海龟突破策略生成交易信号，你需要传入股票代码")
        print("  - __figure__: 绘制回测结果对比图，你需要传入回测结果的 DataFrame 列表和策略名称列表")
        print("  - __comparison__: 输出回测结果对比，你需要传入回测结果的 DataFrame 列表、策略名称列表和股票代码")


    def set_parameters(self, path_DATA, path_OUTPUT, STD, EDD, INITIAL_CASH, SYMBOLS):
        self.path_DATA = path_DATA
        self.path_OUTPUT = path_OUTPUT
        self.STD = STD
        self.EDD = EDD
        self.INITIAL_CASH = INITIAL_CASH
        self.SYMBOLS = SYMBOLS

    def evaluation(self, df, generator_name):
        log_mw = []
        max_value = df['Total Value'].iloc[0]
        max_withdrawal = 0
        for i, date in enumerate(df['Date']):
            if df['Total Value'].iloc[i] > max_value:
                max_value = df['Total Value'].iloc[i]
            else:
                max_withdrawal = max(max_withdrawal, (max_value - df['Total Value'].iloc[i]) / max_value)
            log_mw.append((date, max_withdrawal))
        log_mw_df = pd.DataFrame(log_mw, columns=['Date', 'Max Withdrawal'])
        
        os.makedirs(os.path.join(self.path_OUTPUT, f'{self.SYMBOLS}', f'log_{generator_name}'), exist_ok=True)
        log_mw_df.plot(x='Date', y='Max Withdrawal', figsize=(12, 6))
        plt.savefig(os.path.join(self.path_OUTPUT, f'{self.SYMBOLS}', f'log_{generator_name}', 'max_withdrawal.png'))
        plt.close()
        
        sharpe_ratio = (df['Total Value'].pct_change().mean() / df['Total Value'].pct_change().std()) * np.sqrt(252)
        annual_return = (df['Total Value'].iloc[-1] / df['Total Value'].iloc[0]) ** (252 / len(df)) - 1
        return sharpe_ratio, annual_return, max_withdrawal

    def evaluation_no_fig(self, df):
        log_mw = []
        max_value = df['Total Value'].iloc[0]
        max_withdrawal = 0
        for i, date in enumerate(df['Date']):
            if df['Total Value'].iloc[i] > max_value:
                max_value = df['Total Value'].iloc[i]
            else:
                max_withdrawal = max(max_withdrawal, (max_value - df['Total Value'].iloc[i]) / max_value)
            log_mw.append((date, max_withdrawal))
        
        sharpe_ratio = (df['Total Value'].pct_change().mean() / df['Total Value'].pct_change().std()) * np.sqrt(252)
        annual_return = (df['Total Value'].iloc[-1] / df['Total Value'].iloc[0]) ** (252 / len(df)) - 1
        return sharpe_ratio, annual_return, max_withdrawal

    def run_backtest(self, signal_generator):
        generator_name = f'{signal_generator.__name__}'
        weight = 1
        cash = self.INITIAL_CASH
        share = 0
        value = cash
        price = None
        log = []
        signal = 0
        history_df_list = []  
        os.makedirs(os.path.join(self.path_OUTPUT, f'{self.SYMBOLS}'), exist_ok=True)
        os.makedirs(os.path.join(self.path_OUTPUT, f'{self.SYMBOLS}', f'log_{generator_name}'), exist_ok=True)
        os.makedirs(os.path.join(self.path_OUTPUT, f'{self.SYMBOLS}', f'log_{generator_name}'), exist_ok=True)
        log_path = os.path.join(self.path_OUTPUT, f'{self.SYMBOLS}', f'log_{generator_name}', 'log.txt')
        
        with open(log_path, 'w', encoding='utf-8') as f:
            f.write("回测开始，基本信息如下：\n")
            f.write(f"数据存放路径: {self.path_DATA}\n")
            f.write(f"回测输出路径: {self.path_OUTPUT}\n")
            f.write(f"回测开始日期: {self.STD}\n")
            f.write(f"回测结束日期: {self.EDD}\n")
            f.write(f"初始资金: {self.INITIAL_CASH}\n")
            f.write(f"回测股票: {self.SYMBOLS}\n")

        for i, date in enumerate(pd.date_range(start=self.STD, end=self.EDD)):
            date_str = pd.to_datetime(date).strftime('%Y-%m-%d')
            file_path = f"{self.path_DATA}/{date_str}.csv"

            if os.path.exists(file_path):
                df = pd.read_csv(file_path)
                mask = df['symbol'] == self.SYMBOLS
                if mask.any():
                    price = round(df.loc[mask, 'price'].values[0] * 100, 1)
                    history_df_list.append((date_str, df.loc[mask], value))
                else:
                    price = None
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(f"日期: {date_str}, 股票: {self.SYMBOLS}, 数据不存在\n")
            else:
                price = None

           
            if price is not None:
                if signal > 0 and weight > 0:
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(f"日期: {date_str}, 买入信号触发，买入股票\n")
                    real_signal = min(signal, weight)
                    change = int((real_signal / weight) * cash / (price * (1 + self.FEE_RATE)))
                    share += change
                    old_cash = cash
                    cash -= change * (price * (1 + self.FEE_RATE))
                    cash = round(cash, 2)
                    weight = weight * cash / old_cash
                    signal = 0
                    
                elif signal < 0 and weight < 1:
                    real_signal = max(signal, weight - 1)
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(f"日期: {date_str}, 卖出信号触发，卖出股票\n")
                    change = int(share * (real_signal / (1 - weight)))
                    neg = -change
                    weightchange = (neg / share) * (1 - weight) if share != 0 else 0
                    cash -= change * (price * (1 - self.FEE_RATE))
                    cash = round(cash, 2)
                    share += change
                    signal = 0
                    weight = weight + weightchange
                elif signal != 0:
                    signal = 0  

            
            if price is not None:
                current_signal = signal_generator(i, date_str, history_df_list, self.SYMBOLS, weight, value)
                if current_signal > 0:
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(f"日期: {date_str}, 买入信号\n")
                    signal = current_signal
                elif current_signal < 0:
                    with open(log_path, 'a', encoding='utf-8') as f:
                        f.write(f"日期: {date_str}, 卖出信号\n")
                    signal = current_signal

            
            if price is not None:
                value = round(cash + share * price, 2)
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(f"日期: {date_str}, 资产价值: {value}, 现金: {cash}, 股票数量: {share}\n")
                log.append([date_str, value])

        
        log_df = pd.DataFrame(log, columns=['Date', 'Total Value'])
        log_df.plot(x='Date', y='Total Value', figsize=(12, 6))

        plt.savefig(os.path.join(self.path_OUTPUT, f'{self.SYMBOLS}', f'log_{generator_name}', 'backtest_result.png'))
        plt.close()

        print(f"回测完成，结果已保存至 {os.path.join(self.path_OUTPUT, f'{self.SYMBOLS}', f'log_{generator_name}', 'backtest_result.png')}")
        evaluation_results = self.evaluation(log_df, generator_name)

        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(f"夏普比率: {evaluation_results[0]}\n")
            f.write(f"年化收益率: {evaluation_results[1]}\n")
            f.write(f"最大回撤: {evaluation_results[2]}\n")

        return log_df


    def method_1(self):
        
        def base(i, date_str, history, symbol, weight, value):
            return 1
        return self.run_backtest(base)

    def method_2(self):
        
        def Macd_with_Kdj(i, date_str, history, symbol, weight, value):
            if len(history) < 5:
                return 0
            
            recent_5 = history[-5:]
            low_list = [h[1]['low'].values[0] for h in recent_5]
            high_list = [h[1]['high'].values[0] for h in recent_5]
            
            macd_list = [
                h[1]['EMA_12'].values[0] - h[1]['EMA_26'].values[0] - h[1]['EMA(EMA_12 - EMA_26)_9'].values[0]
                for h in recent_5
            ]
            
            k = recent_5[-1][1]['K'].values[0]
            d = recent_5[-1][1]['D'].values[0]

            if low_list[-1] == min(low_list) and macd_list[-1] != min(macd_list) and k > 20 and d > 20:
                return 1
            elif high_list[-1] == max(high_list) and macd_list[-1] != max(macd_list) and k < 80 and d < 80:
                return -1
            return 0

        return self.run_backtest(Macd_with_Kdj)

    def method_3(self):
        
        def MACD_Zero_Cross(i, date_str, history, symbol, weight, value):
            if len(history) < 2:
                return 0
            
            recent_2 = history[-2:]
            macd_prev = recent_2[0][1]['EMA_12'].values[0] - recent_2[0][1]['EMA_26'].values[0] - recent_2[0][1]['EMA(EMA_12 - EMA_26)_9'].values[0]
            macd_curr = recent_2[1][1]['EMA_12'].values[0] - recent_2[1][1]['EMA_26'].values[0] - recent_2[1][1]['EMA(EMA_12 - EMA_26)_9'].values[0]

            if macd_curr > 0 and macd_prev < 0:
                return 1
            elif macd_curr < 0 and macd_prev > 0:
                return -1
            return 0

        return self.run_backtest(MACD_Zero_Cross)

    def method_4(self):
        def MA5_Cross_MA20(i, date_str, history, symbol, weight, value):
            if len(history) < 20:
                return 0
            recent_20 = history[-20:]
            
            ma5_prev = np.mean([h[1]['price'].values[0] for h in recent_20[-6:-1]])
            ma5_curr = np.mean([h[1]['price'].values[0] for h in recent_20[-5:]])
            ma20_prev = np.mean([h[1]['price'].values[0] for h in recent_20[-21:-1]])
            ma20_curr = np.mean([h[1]['price'].values[0] for h in recent_20[-20:]])

            if ma5_curr > ma20_curr and ma5_prev <= ma20_prev:
                return 1
            elif ma5_curr < ma20_curr and ma5_prev >= ma20_prev:
                return -1
            return 0
        return self.run_backtest(MA5_Cross_MA20)

    def method_5(self):
        def turtle(i, date_str, history, symbol, weight, value):
            if len(history) < 21:
                return 0
            
            recent_20 = history[-21: -1]
            high_20 = max([h[1]['high'].values[0] for h in recent_20])
            low_20 = min([h[1]['low'].values[0] for h in recent_20])
            price_curr = history[-1][1]['price'].values[0]

            if price_curr > high_20:
                return 1
            elif price_curr < low_20:
                return -1
            return 0
        return self.run_backtest(turtle)

    def method_6(self):
        def counter(i, date_str, history, symbol, weight, value):
        
            if len(history) < 5:
                return 0
            prices = [h[1]["price"].iloc[0] for h in history[-5:]]
            if prices[-1] < prices[-2] and prices[-2] < prices[-3] and (prices[-1] - prices[-3]) / prices[-3] < -0.03:
                return 0.2  
            elif prices[-1] > prices[-2] and prices[-2] > prices[-3] and (prices[-1] - prices[-3]) / prices[-3] > 0.03:
                return -0.2

            return 0 
        return self.run_backtest(counter)

    def method_4_5(self):
        def turtle(i, date_str, history, symbol, weight, value):
            if len(history) < 21:
                return 0
                    
            recent_20 = history[-21: -1]
            high_20 = max([h[1]['high'].values[0] for h in recent_20])
            low_20 = min([h[1]['low'].values[0] for h in recent_20])
            price_curr = history[-1][1]['price'].values[0]
        
            if price_curr > high_20:
                return 1
            elif price_curr < low_20:
                return -1
            return 0
        def MA5_Cross_MA20(i, date_str, history, symbol, weight, value):
            if len(history) < 20:
                return 0
            
            recent_20 = history[-20:]
            ma5_prev = np.mean([h[1]['price'].values[0] for h in recent_20[-6:-1]])
            ma5_curr = np.mean([h[1]['price'].values[0] for h in recent_20[-5:]])
            ma20_prev = np.mean([h[1]['price'].values[0] for h in recent_20[-21:-1]])
            ma20_curr = np.mean([h[1]['price'].values[0] for h in recent_20[-20:]])

            if ma5_curr > ma20_curr and ma5_prev <= ma20_prev:
                return 1
            elif ma5_curr < ma20_curr and ma5_prev >= ma20_prev:
                return -1
            return 0
        def combined_strategy(i, date_str, history, symbol, weight, value):
            tip1 = turtle(i, date_str, history, symbol, weight, value)
            tip2 = MA5_Cross_MA20(i, date_str, history, symbol, weight, value)
            if tip1 > 0 or tip2 > 0:
                return 1
            elif tip1 < 0 or tip2 < 0:
                return -1
            else:
                return 0
        return self.run_backtest(combined_strategy)

    def method_7(self):
        def bollinger_strategy(i, date_str, history, symbol, weight, value):

            window = 20
            num_std = 2.0
            if len(history) < window:
                return 0
            prices = []
            for h in history[-window:]:
                df = h[1]
                if "price" in df and not df["price"].empty:
                    prices.append(df["price"].iloc[0])
                else:
                    return 0 

            if len(prices) < window:
                return 0

            prices = np.array(prices)

            
            ma = np.mean(prices)    
            std = np.std(prices)    

            upper_band = ma + num_std * std     
            lower_band = ma - num_std * std 
            current_price = prices[-1]  

    
            if current_price < lower_band:
                return 0.2

            
            elif current_price > upper_band:
                return -0.2

        
            else:
                return 0

        return self.run_backtest(bollinger_strategy)

    def method_8(self):

        def er_turtle(i, date_str, history, symbol, weight, value, n_period=20, er_threshold=0.10):
            
            if len(history) < n_period + 1:
                return 0

   
            closes = np.array([h[1]['price'].values[0] for h in history[-n_period - 1 :]])

   
            net_change = abs(closes[-1] - closes[0])

            daily_changes = np.abs(np.diff(closes))
            sum_volatility = np.sum(daily_changes)

            er = net_change / sum_volatility if sum_volatility != 0 else 0

            if er <= er_threshold:
                return -1

            recent_20 = history[-n_period - 1 : -1] 
            high_20 = max([h[1]['high'].values[0] for h in recent_20])
            low_20 = min([h[1]['low'].values[0] for h in recent_20])
            price_curr = history[-1][1]['price'].values[0]

            if price_curr > high_20:
                return 1  
            elif price_curr < low_20:
                return -1 
            else:
                return 0  

        return self.run_backtest(er_turtle)

    def method_9(self):

        def gk_skew_strategy(i, date_str, history, symbol, weight, value, window=14):
            """基于 Garman-Klass 波动率与日内偏斜的动量策略

            :param window: 计算波动率与偏斜均值的回溯窗口
            """
            if len(history) < window + 2:
                return 0

            opens = np.array([h[1]['open'].values[0] for h in history])
            highs = np.array([h[1]['high'].values[0] for h in history])
            lows = np.array([h[1]['low'].values[0] for h in history])
            closes = np.array([h[1]['price'].values[0] for h in history])

            # 1. 计算 Garman-Klass 波动率序列
            eps = 1e-8
            log_hl = np.log((highs + eps) / (lows + eps))
            log_co = np.log((closes + eps) / (opens + eps))

            gk_vol = 0.5 * (log_hl**2) - (2 * np.log(2) - 1) * (log_co**2)

            # 2. 计算日内位置偏斜 Range Skew (0~1)
            range_hl = highs - lows
            range_hl = np.where(range_hl == 0, eps, range_hl)
            skew = (closes - lows) / range_hl

            # 3. 提取近期统计量
            recent_gk_vol = gk_vol[-window:]
            recent_skew = skew[-window:]

            vol_mean = np.mean(recent_gk_vol)
            vol_current = recent_gk_vol[-1]
            skew_mean = np.mean(recent_skew)

            price_curr = closes[-1]
            price_prev = closes[-2]

            # 4. 条件判断
            is_accumulating = skew_mean > 0.60  # 尾盘多头强控盘吸筹
            vol_expanding = (
                vol_current > 1.2 * vol_mean
            )  # 波动率从压缩状态重新放大爆发
            price_up = price_curr > price_prev  # 今日价格动量向上

            # 5. 信号输出
            if is_accumulating and vol_expanding and price_up:
                return 1  # 控盘吸筹完成 + 波动率爆发 -> 买入
            elif skew_mean < 0.40 and not price_up:
                return -1  # 尾盘被打压且价格下跌 -> 卖出/平仓
            else:
                return 0  # 观望

        return self.run_backtest(gk_skew_strategy)

    
    
    def __figure__(self, df_list, name_list):
        if not df_list:
            return
        result = pd.DataFrame({'Date': df_list[0]['Date']})
        for i, df in enumerate(df_list):
            result[f'{name_list[i]}'] = df['Total Value']
        
        result.plot(x='Date', figsize=(24, 12))
        plt.title('Backtest Results Comparison')
        plt.savefig(os.path.join(self.path_OUTPUT, f'{self.SYMBOLS}', 'comparison.png'))
        plt.close()

    def __comparison__(self, df_list, name_list, symbol):
        with open(os.path.join(self.path_OUTPUT, f'{symbol}', 'comparison.txt'), 'w', encoding='utf-8') as f:
            f.write("回测结果对比：\n")
            f.write(f'策略  | 夏普比率 | 年化收益率 | 最大回撤\n')
            for i, df in enumerate(df_list):
                sharpe_ratio, annual_return, max_withdrawal = self.evaluation_no_fig(df)
                f.write(f"{name_list[i]} | {sharpe_ratio} | {annual_return} | {max_withdrawal}\n")
        self.__figure__(df_list, name_list)

    def __automate__load(self, symbol_list):
        pass

    
    def Trade_turtle(self, symbol):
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
        
        print(f"今天是 {history_df_list[-1][0]}，对于 {symbol}，以下为过去 20 个交易日的最高价和最低价：")

        print("max_value:", max([h[1]['high'].values[0] for h in history_df_list]))
        print("min_value:", min([h[1]['low'].values[0] for h in history_df_list]))

        print("若目前手中持有该股票，则下一个交易日 min_value 的条件单")
        print("若目前手中未持有该股票，则下一个交易日 max_value 的条件单")

        return 0




    