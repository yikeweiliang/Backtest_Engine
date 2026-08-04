# ETF 回测引擎 GUI

界面层位于 `GUI/` 目录。`SUPPORT/DOWNLOAD.py` 与 `SUPPORT/MACD.py`
已封装为函数以便界面调用（逻辑不变，直接运行脚本行为不变）。

## 运行

```bash
python GUI/main.py
```

在项目根目录或任意目录下运行均可（界面会自动定位项目根目录）。

## 功能

- 选择标的、回测区间、初始资金、手续费率
- 勾选策略运行回测（引擎内置 9 种，可多选）
- 展示指标对比表（夏普比率 / 年化收益率 / 最大回撤）
- 展示资产曲线对比图（comparison.png）
- 查看最近 20 个交易日高低点（海龟策略实时信号参考）
- 一键打开输出目录
- 「数据维护」页：股票池维护、按股票循环下载 + 自动清洗、计算 MACD/KDJ 指标

界面已自动配置 matplotlib 中文字体（优先微软雅黑，找不到时回退到黑体/宋体等），
资产曲线对比图里的中文图例可以正常显示，不会出现方框乱码。

## 数据维护

- **股票池维护**：在列表中增删标的，点「保存股票池」写入 `GUI/stock_pool.txt`，
  下载与指标计算都使用该股票池
- **数据下载 + 清洗**：按股票池循环下载整段历史（每只股票一次请求，减少
  TickFlow 频率限制的影响），原始文件写入 `UNCLEANED/`，随后自动调用
  `UNCLEANED/DEAL.py` 清洗合并到 `DATA/` 的按天文件
- **仅清洗 UNCLEANED**：不重新下载，只把 `UNCLEANED/` 中股票池对应的原始文件
  重新清洗合并一遍
- **MACD/KDJ 指标**：勾选标的，为 `DATA/` 每日文件计算并写回
  `EMA_12`、`EMA_26`、`EMA(EMA_12 - EMA_26)_9`、`rsv`、`K`、`D`、`J` 列

注意：下载清洗会重建每日文件并清空指标列，之后需要重新计算指标再回测。

## 已知说明

每个策略独立运行，失败不会影响其它策略，原因会显示在结果表中。

当前引擎中仅以下策略可正常使用：

- 买入持有 (method_1)
- MA5 × MA20 金叉死叉 (method_4)
- 海龟突破 (method_5)
- 逆势 Counter (method_6)
- Bollinger (method_7)
- ER-Turtle (method_8)
- GK-Skew (method_9)

其余策略的失败原因：

- method_2 / method_3：依赖 `MACD.py` 写入的 EMA/KDJ 指标列，当前 `DATA` 中没有这些列

method_2 / method_3 的指标列可通过「数据维护」页的指标计算功能生成。

## 依赖

pandas、numpy、matplotlib、Pillow、tickflow（本机已安装）。
