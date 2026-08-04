# -*- coding: utf-8 -*-
"""
ETF 回测引擎图形界面 (GUI)

说明:
  - 本目录是新增的界面层，界面只调用现有引擎与工具脚本
  - 直接复用 BASE/backtest_ai.py 中的 Figuration 回测引擎
  - 运行方式: python GUI/main.py   (在项目根目录或任意目录均可)

功能:
  1. 选择标的(ETF)、回测区间、初始资金、手续费率
  2. 勾选需要回测的策略 (引擎内置 9 种)
  3. 运行后展示指标对比表 + 资产曲线对比图
  4. 查看最近 20 个交易日高低点 (海龟策略的实时信号参考)
  5. 「数据维护」页: 股票池维护 + 按股票循环下载 TickFlow 数据 + 自动清洗
  6. MACD/KDJ 指标计算（按股票池）

注意:
  每个策略独立运行，某个策略失败不会影响其它策略，
  失败原因会显示在结果表中。
"""

import contextlib
import io
import math
import os
import queue
import sys
import threading
import traceback
from datetime import datetime, timedelta
from pathlib import Path

# 必须在导入 backtest_ai 之前切换为 Agg 后端，避免 matplotlib 默认后端与 tkinter 冲突
import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib import font_manager

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT / "BASE"))
sys.path.append(str(PROJECT_ROOT))


def _setup_chinese_font():
    """配置 matplotlib 中文字体，避免图例中的中文显示为方框"""
    candidates = [
        "Microsoft YaHei",   # 微软雅黑
        "SimHei",            # 黑体
        "SimSun",            # 宋体
        "DengXian",          # 等线
        "KaiTi",             # 楷体
        "Microsoft JhengHei",
        "Arial Unicode MS",
    ]

    def _pick():
        available = {f.name for f in font_manager.fontManager.ttflist}
        return next((c for c in candidates if c in available), None)

    chosen = _pick()

    # 兜底：手动注册 Windows 字体目录里的常见中文字体文件
    if chosen is None:
        win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        for file_name in (
            "msyh.ttc", "msyh.ttf", "simhei.ttf",
            "simsun.ttc", "Deng.ttf", "simkai.ttf",
        ):
            font_path = win_fonts / file_name
            if font_path.exists():
                try:
                    font_manager.fontManager.addfont(str(font_path))
                except Exception:
                    continue
        chosen = _pick()

    if chosen:
        plt.rcParams["font.sans-serif"] = [chosen] + [
            f for f in plt.rcParams["font.sans-serif"] if f != chosen
        ]
    plt.rcParams["axes.unicode_minus"] = False
    return chosen


CHINESE_FONT = _setup_chinese_font()

import tkinter as tk
from tkinter import ttk, messagebox

from backtest_ai import Figuration


def _load_tool_module(name, path):
    """按文件路径加载工具模块，避免 SUPPORT/ 目录与 BASE/SUPPORT.py 同名冲突"""
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


try:
    _download_mod = _load_tool_module(
        "download_tool", PROJECT_ROOT / "SUPPORT" / "DOWNLOAD.py"
    )
    _macd_mod = _load_tool_module(
        "macd_tool", PROJECT_ROOT / "SUPPORT" / "MACD.py"
    )
    _deal_mod = _load_tool_module(
        "deal_tool", PROJECT_ROOT / "UNCLEANED" / "DEAL.py"
    )
    download_data_for_date = _download_mod.download_data_for_date
    download_all_stocks = _download_mod.download_all_stocks
    compute_macd_kdj = _macd_mod.compute_macd_kdj
    clean_files = _deal_mod.clean_files
except Exception:
    download_data_for_date = None
    download_all_stocks = None
    compute_macd_kdj = None
    clean_files = None


@contextlib.contextmanager
def _captured_output():
    """临时接管 stdout/stderr，避免线程内第三方库的打印内容在 GBK 控制台崩溃"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        yield


try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None
    ImageTk = None


STRATEGIES = [
    ("method_1", "买入持有 (Base)"),
    ("method_2", "MACD + KDJ"),
    ("method_3", "MACD 零轴穿越"),
    ("method_4", "MA5 × MA20 金叉死叉"),
    ("method_5", "海龟突破 (Turtle)"),
    ("method_6", "逆势 Counter"),
    ("method_7", "布林带 (Bollinger)"),
    ("method_8", "ER 过滤海龟"),
    ("method_9", "GK 波动率 + 偏斜"),
]

DEFAULT_SYMBOLS = [
    "159530.SZ", "159735.SZ", "159740.SZ", "159934.SZ",
    "510310.SH", "513100.SH", "513650.SH", "588000.SH",
]

POOL_FILE = PROJECT_ROOT / "GUI" / "stock_pool.txt"


def _load_pool():
    """从 GUI/stock_pool.txt 读取股票池，文件不存在或为空时回退到默认 8 只"""
    try:
        symbols = [
            line.strip()
            for line in POOL_FILE.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        return symbols or list(DEFAULT_SYMBOLS)
    except Exception:
        return list(DEFAULT_SYMBOLS)


def _save_pool(symbols):
    POOL_FILE.write_text("\n".join(symbols) + "\n", encoding="utf-8")


class BacktestApp:
    """回测引擎的 tkinter 图形界面"""

    def __init__(self, root):
        self.root = root
        self.msg_queue = queue.Queue()
        self.running = False
        self.data_busy = False
        self._tk_img = None

        self.symbols = self._load_symbols()
        self.pool = _load_pool()
        try:
            if not POOL_FILE.exists():
                _save_pool(self.pool)
        except Exception:
            pass

        self.var_symbol = tk.StringVar(
            value=self.symbols[0] if self.symbols else DEFAULT_SYMBOLS[0]
        )
        self.var_std = tk.StringVar(value="2025-03-03")
        self.var_edd = tk.StringVar(value=self._last_data_date())
        self.var_cash = tk.StringVar(value="20000")
        self.var_fee = tk.StringVar(value="0.005")
        self.var_dl_start = tk.StringVar(value=self._next_data_date())
        self.var_dl_end = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.var_pool_add = tk.StringVar()
        self.var_macd_symbols = {
            sym: tk.BooleanVar(value=True) for sym in self.pool
        }
        self.var_strategy = {
            method: tk.BooleanVar(value=(method == "method_1"))
            for method, _ in STRATEGIES
        }
        font_note = (
            f"就绪 · 中文字体: {CHINESE_FONT}"
            if CHINESE_FONT
            else "就绪 · 未找到中文字体，图例中文可能显示为方框"
        )
        self.status_var = tk.StringVar(value=font_note)

        self._build_ui()
        self.root.after(120, self._poll_queue)

    # ------------------------------------------------------------------ UI

    def _build_ui(self):
        self.root.title("ETF 回测引擎")
        self.root.geometry("1240x800")
        self.root.minsize(1020, 660)

        main = ttk.Frame(self.root, padding=8)
        main.pack(fill="both", expand=True)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(0, weight=1)

        # ---- 左侧: 参数面板 ----
        left = ttk.Frame(main, width=330)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left.grid_propagate(False)

        cfg = ttk.LabelFrame(left, text="标的与回测区间", padding=8)
        cfg.pack(fill="x", pady=(0, 8))
        cfg.columnconfigure(1, weight=1)

        ttk.Label(cfg, text="标的 (symbol):").grid(row=0, column=0, sticky="w")
        self.symbol_combo = ttk.Combobox(
            cfg, textvariable=self.var_symbol, values=self.symbols,
            state="readonly", width=20,
        )
        self.symbol_combo.grid(row=0, column=1, sticky="ew", pady=2)

        ttk.Label(cfg, text="开始日期:").grid(row=1, column=0, sticky="w")
        ttk.Entry(cfg, textvariable=self.var_std, width=22).grid(
            row=1, column=1, sticky="ew", pady=2
        )

        ttk.Label(cfg, text="结束日期:").grid(row=2, column=0, sticky="w")
        ttk.Entry(cfg, textvariable=self.var_edd, width=22).grid(
            row=2, column=1, sticky="ew", pady=2
        )
        ttk.Label(cfg, text="日期格式 YYYY-MM-DD").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(4, 0)
        )

        money = ttk.LabelFrame(left, text="资金与费用", padding=8)
        money.pack(fill="x", pady=(0, 8))
        money.columnconfigure(1, weight=1)

        ttk.Label(money, text="初始资金:").grid(row=0, column=0, sticky="w")
        ttk.Entry(money, textvariable=self.var_cash, width=22).grid(
            row=0, column=1, sticky="ew", pady=2
        )
        ttk.Label(money, text="手续费率:").grid(row=1, column=0, sticky="w")
        ttk.Entry(money, textvariable=self.var_fee, width=22).grid(
            row=1, column=1, sticky="ew", pady=2
        )
        ttk.Label(money, text="例如 0.005 表示 0.5%").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(4, 0)
        )

        strat = ttk.LabelFrame(left, text="回测策略", padding=8)
        strat.pack(fill="both", expand=True, pady=(0, 8))
        for i, (method, name) in enumerate(STRATEGIES):
            ttk.Checkbutton(
                strat, text=name, variable=self.var_strategy[method]
            ).grid(row=i, column=0, sticky="w", pady=1)

        strat_btns = ttk.Frame(strat)
        strat_btns.grid(row=len(STRATEGIES), column=0, sticky="ew", pady=(6, 0))
        ttk.Button(strat_btns, text="全选", command=self._check_all).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(strat_btns, text="清空", command=self._check_none).pack(side="left")

        action = ttk.Frame(left)
        action.pack(fill="x")

        self.run_btn = ttk.Button(action, text="▶ 运行回测", command=self.on_run)
        self.run_btn.pack(fill="x", pady=(0, 6))
        ttk.Button(action, text="最近 20 日高低点", command=self.on_tail).pack(
            fill="x", pady=(0, 6)
        )
        ttk.Button(action, text="打开输出目录", command=self.on_open_output).pack(
            fill="x"
        )

        self.progress = ttk.Progressbar(left, mode="indeterminate")
        self.progress.pack(fill="x", pady=(10, 4))
        ttk.Label(left, textvariable=self.status_var, wraplength=310).pack(fill="x")

        # ---- 右侧: Notebook（回测 / 数据维护）----
        right = ttk.Frame(main)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)

        self.notebook = ttk.Notebook(right)
        self.notebook.grid(row=0, column=0, sticky="nsew")

        # ---- 回测页 ----
        backtest_tab = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(backtest_tab, text="回测")
        backtest_tab.rowconfigure(1, weight=1)
        backtest_tab.columnconfigure(0, weight=1)

        res = ttk.LabelFrame(backtest_tab, text="回测结果", padding=6)
        res.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        cols = ("strategy", "sharpe", "annual", "mdd")
        self.tree = ttk.Treeview(res, columns=cols, show="headings", height=8)
        self.tree.heading("strategy", text="策略")
        self.tree.heading("sharpe", text="夏普比率")
        self.tree.heading("annual", text="年化收益率")
        self.tree.heading("mdd", text="最大回撤")
        self.tree.column("strategy", width=200, anchor="w")
        for col in ("sharpe", "annual", "mdd"):
            self.tree.column(col, width=110, anchor="center")
        self.tree.pack(fill="x")
        self.tree.tag_configure("neg", foreground="#c0392b")
        self.tree.tag_configure("fail", foreground="#8b0000")

        chart_frame = ttk.LabelFrame(
            backtest_tab, text="资产曲线对比 (comparison.png)", padding=6
        )
        chart_frame.grid(row=1, column=0, sticky="nsew")
        chart_frame.columnconfigure(0, weight=1)
        chart_frame.rowconfigure(0, weight=1)

        self.chart_label = ttk.Label(
            chart_frame, text="运行回测后，这里会显示对比图", anchor="center"
        )
        self.chart_label.grid(row=0, column=0, sticky="nsew")

        # ---- 数据维护页 ----
        data_tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(data_tab, text="数据维护")
        self._build_data_tab(data_tab)

    def _build_data_tab(self, parent):
        """股票池维护 + 下载清洗 + 指标计算"""
        parent.columnconfigure(0, weight=1)

        # ---- 股票池维护 ----
        pool = ttk.LabelFrame(parent, text="股票池维护", padding=10)
        pool.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        pool.columnconfigure(0, weight=1)

        list_frame = ttk.Frame(pool)
        list_frame.grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 6))
        list_frame.columnconfigure(0, weight=1)

        self.pool_list = tk.Listbox(list_frame, height=5, exportselection=False)
        self.pool_list.grid(row=0, column=0, sticky="nsew")
        pool_scroll = ttk.Scrollbar(
            list_frame, orient="vertical", command=self.pool_list.yview
        )
        pool_scroll.grid(row=0, column=1, sticky="ns")
        self.pool_list.configure(yscrollcommand=pool_scroll.set)
        self._refresh_pool_list()

        ttk.Entry(pool, textvariable=self.var_pool_add, width=14).grid(
            row=1, column=0, sticky="w", pady=2
        )
        ttk.Button(pool, text="添加", command=self.on_pool_add).grid(
            row=1, column=1, sticky="w", padx=(6, 0)
        )
        ttk.Button(pool, text="删除选中", command=self.on_pool_remove).grid(
            row=1, column=2, sticky="w", padx=(6, 0)
        )
        ttk.Button(pool, text="保存股票池", command=self.on_pool_save).grid(
            row=1, column=3, sticky="w", padx=(6, 0)
        )
        ttk.Label(
            pool,
            text="下载与指标计算都使用该股票池，修改后记得点「保存股票池」。",
        ).grid(row=2, column=0, columnspan=4, sticky="w", pady=(4, 0))

        # ---- 数据下载 + 清洗 ----
        dl = ttk.LabelFrame(parent, text="数据下载 + 清洗 (TickFlow)", padding=10)
        dl.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        dl.columnconfigure(1, weight=1)

        ttk.Label(dl, text="开始日期:").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Entry(dl, textvariable=self.var_dl_start, width=16).grid(
            row=0, column=1, sticky="w", pady=2
        )
        ttk.Label(dl, text="结束日期:").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(dl, textvariable=self.var_dl_end, width=16).grid(
            row=1, column=1, sticky="w", pady=2
        )
        ttk.Label(
            dl,
            text="按股票池循环下载整段历史（每只一次请求，减少频率限制影响），\n"
            "下载后自动用 UNCLEANED/DEAL.py 清洗合并到 DATA/。",
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))

        self.dl_btn = ttk.Button(dl, text="开始下载并清洗", command=self.on_download)
        self.dl_btn.grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.clean_btn = ttk.Button(dl, text="仅清洗 UNCLEANED", command=self.on_clean)
        self.clean_btn.grid(row=3, column=1, sticky="w", pady=(8, 0))

        # ---- MACD / KDJ ----
        macd = ttk.LabelFrame(parent, text="MACD / KDJ 指标计算", padding=10)
        macd.grid(row=2, column=0, sticky="nsew")
        macd.columnconfigure(0, weight=1)
        parent.rowconfigure(2, weight=1)

        ttk.Label(
            macd,
            text="选择要计算指标的标的（按股票池，计算后写回 DATA/ 每日文件）:",
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        self.macd_chk_frame = ttk.Frame(macd)
        self.macd_chk_frame.grid(row=1, column=0, sticky="w")
        self._refresh_macd_symbols()

        self.macd_btn = ttk.Button(macd, text="计算指标", command=self.on_macd)
        self.macd_btn.grid(row=2, column=0, sticky="w", pady=(8, 0))

        ttk.Label(
            macd,
            text="提示: 下载清洗会重建每日文件并清空指标列，之后请重新计算指标。",
        ).grid(row=3, column=0, sticky="w", pady=(8, 0))

    # ------------------------------------------------------------ 数据工具

    def _load_symbols(self):
        """从 DATA 目录最新的文件里读取全部 symbol"""
        try:
            files = sorted((PROJECT_ROOT / "DATA").glob("*.csv"))
            if not files:
                return list(DEFAULT_SYMBOLS)
            df = pd.read_csv(files[-1])
            syms = sorted(df["symbol"].unique().tolist())
            return syms or list(DEFAULT_SYMBOLS)
        except Exception:
            return list(DEFAULT_SYMBOLS)

    def _last_data_date(self):
        try:
            files = sorted((PROJECT_ROOT / "DATA").glob("*.csv"))
            return files[-1].stem if files else "2026-07-30"
        except Exception:
            return "2026-07-30"

    def _next_data_date(self):
        """DATA 最后一个交易日 + 1 天，作为下载起始日期的默认值"""
        try:
            last = datetime.strptime(self._last_data_date(), "%Y-%m-%d").date()
            return (last + timedelta(days=1)).isoformat()
        except Exception:
            return datetime.now().strftime("%Y-%m-%d")

    # ------------------------------------------------------------ 事件处理

    def _check_all(self):
        for var in self.var_strategy.values():
            var.set(True)

    def _check_none(self):
        for var in self.var_strategy.values():
            var.set(False)

    def on_run(self):
        if self.running:
            return
        if self.data_busy:
            messagebox.showinfo("提示", "数据下载/指标计算正在运行，请先等待其完成")
            return
        cfg = self._collect_config()
        if cfg is None:
            return
        self._set_running(True)
        self.status_var.set("开始回测 ...")
        threading.Thread(target=self._worker, args=(cfg,), daemon=True).start()

    def on_tail(self):
        """查看最近 20 个交易日高低点 (海龟突破参考)"""
        symbol = self.var_symbol.get().strip()
        if not symbol:
            return

        def job():
            try:
                bt = Figuration()
                bt.set_parameters(
                    path_DATA=str(PROJECT_ROOT / "DATA"),
                    path_OUTPUT=str(PROJECT_ROOT / "OUTPUT"),
                    STD="2022-03-03",
                    EDD="2026-12-31",
                    INITIAL_CASH=20000,
                    SYMBOLS=symbol,
                )
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    bt.Trade_turtle(symbol)
                self.msg_queue.put(("tail", buf.getvalue()))
            except Exception:
                self.msg_queue.put(("error", traceback.format_exc()))

        threading.Thread(target=job, daemon=True).start()

    def on_open_output(self):
        out_dir = PROJECT_ROOT / "OUTPUT"
        try:
            os.startfile(str(out_dir))
        except Exception:
            messagebox.showinfo("输出目录", str(out_dir))

    def _set_running(self, running):
        self.running = running
        if running:
            self.run_btn.configure(state="disabled")
            self.progress.start(12)
        else:
            self.run_btn.configure(state="normal")
            self.progress.stop()

    # ------------------------------------------------------------ 数据维护

    def on_download(self):
        if self.data_busy:
            return
        if self.running:
            messagebox.showinfo("提示", "回测正在运行，请先等待其完成")
            return
        if download_all_stocks is None or clean_files is None:
            messagebox.showerror(
                "模块缺失", "SUPPORT/DOWNLOAD.py 或 UNCLEANED/DEAL.py 导入失败"
            )
            return
        if not self.pool:
            messagebox.showwarning("提示", "股票池为空，请先在股票池维护中添加标的")
            return
        try:
            start = datetime.strptime(
                self.var_dl_start.get().strip(), "%Y-%m-%d"
            ).date()
            end = datetime.strptime(
                self.var_dl_end.get().strip(), "%Y-%m-%d"
            ).date()
        except ValueError:
            messagebox.showerror("参数错误", "下载日期格式应为 YYYY-MM-DD")
            return
        if start > end:
            messagebox.showerror("参数错误", "开始日期不能晚于结束日期")
            return
        self._set_data_busy(True)
        self.status_var.set(
            f"正在下载 {len(self.pool)} 只标的 ({start} ~ {end}) ..."
        )
        threading.Thread(
            target=self._download_worker,
            args=(list(self.pool), start.isoformat(), end.isoformat()),
            daemon=True,
        ).start()

    def _download_worker(self, symbols, start, end):
        try:
            unclean_dir = PROJECT_ROOT / "UNCLEANED"
            unclean_dir.mkdir(exist_ok=True)
            self.msg_queue.put(
                (
                    "download_status",
                    f"正在下载 {len(symbols)} 只标的，每只一次请求 ...",
                )
            )
            with _captured_output():
                paths = download_all_stocks(
                    symbols, start, end, output_dir=str(unclean_dir)
                )
            self.msg_queue.put(
                ("download_status", "下载完成，正在用 DEAL.py 清洗合并到 DATA/ ...")
            )
            with _captured_output():
                clean_files(paths, output_dir=str(PROJECT_ROOT))
            self.msg_queue.put(("download_done", len(symbols)))
        except Exception:
            self.msg_queue.put(("error", traceback.format_exc(), "下载/清洗失败"))

    def on_clean(self):
        if self.data_busy:
            return
        if self.running:
            messagebox.showinfo("提示", "回测正在运行，请先等待其完成")
            return
        if clean_files is None:
            messagebox.showerror("模块缺失", "UNCLEANED/DEAL.py 导入失败")
            return
        unclean_dir = PROJECT_ROOT / "UNCLEANED"
        files = []
        for sym in self.pool:
            files.extend(sorted(unclean_dir.glob(f"{sym}_*.csv")))
        files = [str(f) for f in files]
        if not files:
            messagebox.showinfo("提示", "UNCLEANED 中没有股票池对应的原始文件，请先下载")
            return
        self._set_data_busy(True)
        self.status_var.set(f"正在清洗 {len(files)} 个文件 ...")
        threading.Thread(
            target=self._clean_worker, args=(files,), daemon=True
        ).start()

    def _clean_worker(self, files):
        try:
            with _captured_output():
                clean_files(files, output_dir=str(PROJECT_ROOT))
            self.msg_queue.put(("clean_done", len(files)))
        except Exception:
            self.msg_queue.put(("error", traceback.format_exc(), "清洗失败"))

    def on_macd(self):
        if self.data_busy:
            return
        if self.running:
            messagebox.showinfo("提示", "回测正在运行，请先等待其完成")
            return
        if compute_macd_kdj is None:
            messagebox.showerror("模块缺失", "SUPPORT/MACD.py 导入失败，无法计算指标")
            return
        selected = [
            sym for sym, var in self.var_macd_symbols.items() if var.get()
        ]
        if not selected:
            messagebox.showwarning("提示", "请至少勾选一个标的")
            return
        self._set_data_busy(True)
        self.status_var.set(f"正在计算指标: {', '.join(selected)} ...")
        threading.Thread(
            target=self._macd_worker, args=(selected,), daemon=True
        ).start()

    def _macd_worker(self, selected):
        try:
            with _captured_output():
                compute_macd_kdj(
                    data_dir=str(PROJECT_ROOT / "DATA"), symbols=selected
                )
            self.msg_queue.put(("macd_done", selected))
        except Exception:
            self.msg_queue.put(("error", traceback.format_exc(), "指标计算失败"))

    def _set_data_busy(self, busy):
        self.data_busy = busy
        state = "disabled" if busy else "normal"
        self.dl_btn.configure(state=state)
        self.clean_btn.configure(state=state)
        self.macd_btn.configure(state=state)
        if busy:
            self.progress.start(12)
        else:
            self.progress.stop()

    # ------------------------------------------------------------ 股票池维护

    def on_pool_add(self):
        sym = self.var_pool_add.get().strip()
        if not sym:
            return
        if sym not in self.pool:
            self.pool.append(sym)
            self._refresh_pool_list()
        self.var_pool_add.set("")

    def on_pool_remove(self):
        sel = self.pool_list.curselection()
        if not sel:
            messagebox.showinfo("提示", "请先在列表中选中要删除的标的")
            return
        for idx in reversed(sel):
            sym = self.pool.pop(idx)
            self.var_pool_add.set(sym)  # 放回输入框，方便误删后加回
        self._refresh_pool_list()

    def on_pool_save(self):
        try:
            _save_pool(self.pool)
        except Exception as exc:
            messagebox.showerror("保存失败", str(exc))
            return
        self._refresh_macd_symbols()
        messagebox.showinfo(
            "股票池已保存", "已写入 GUI/stock_pool.txt，并同步到指标计算区。"
        )

    def _refresh_pool_list(self):
        self.pool_list.delete(0, "end")
        for sym in self.pool:
            self.pool_list.insert("end", sym)

    def _refresh_macd_symbols(self):
        self.var_macd_symbols = {
            sym: tk.BooleanVar(value=True) for sym in self.pool
        }
        for child in self.macd_chk_frame.winfo_children():
            child.destroy()
        for i, sym in enumerate(self.pool):
            ttk.Checkbutton(
                self.macd_chk_frame,
                text=sym,
                variable=self.var_macd_symbols[sym],
            ).grid(row=i // 4, column=i % 4, sticky="w", padx=(0, 16), pady=2)

    def _refresh_symbols(self):
        """下载/清洗后刷新回测标的下拉框（按 DATA 实际数据）"""
        self.symbols = self._load_symbols()
        self.symbol_combo.configure(values=self.symbols)

    # ------------------------------------------------------------ 参数与执行

    def _collect_config(self):
        symbol = self.var_symbol.get().strip()
        if not symbol:
            messagebox.showwarning("提示", "请选择标的")
            return None

        try:
            std = datetime.strptime(self.var_std.get().strip(), "%Y-%m-%d").date()
            edd = datetime.strptime(self.var_edd.get().strip(), "%Y-%m-%d").date()
        except ValueError:
            messagebox.showerror("参数错误", "日期格式应为 YYYY-MM-DD")
            return None
        if std > edd:
            messagebox.showerror("参数错误", "开始日期不能晚于结束日期")
            return None

        try:
            cash = float(self.var_cash.get().strip())
            fee = float(self.var_fee.get().strip())
        except ValueError:
            messagebox.showerror("参数错误", "资金与手续费率必须是数字")
            return None
        if cash <= 0 or fee < 0:
            messagebox.showerror("参数错误", "资金需大于 0，手续费率不能为负")
            return None

        selected = [
            (method, name)
            for method, name in STRATEGIES
            if self.var_strategy[method].get()
        ]
        if not selected:
            messagebox.showwarning("提示", "请至少勾选一个策略")
            return None

        return {
            "SYMBOLS": symbol,
            "STD": std.isoformat(),
            "EDD": edd.isoformat(),
            "INITIAL_CASH": cash,
            "FEE_RATE": fee,
            "path_DATA": str(PROJECT_ROOT / "DATA"),
            "path_OUTPUT": str(PROJECT_ROOT / "OUTPUT"),
            "strategies": selected,
        }

    def _worker(self, cfg):
        """后台线程: 逐个策略运行，任一失败不影响其它策略"""
        try:
            bt = Figuration()
            bt.set_parameters(
                path_DATA=cfg["path_DATA"],
                path_OUTPUT=cfg["path_OUTPUT"],
                STD=cfg["STD"],
                EDD=cfg["EDD"],
                INITIAL_CASH=cfg["INITIAL_CASH"],
                SYMBOLS=cfg["SYMBOLS"],
            )

            dfs, names, failed = [], [], []
            total = len(cfg["strategies"])
            for i, (method, name) in enumerate(cfg["strategies"], start=1):
                self.msg_queue.put(
                    ("status", f"[{i}/{total}] 正在运行: {name}")
                )
                try:
                    with _captured_output():
                        df = getattr(bt, method)()
                    dfs.append(df)
                    names.append(name)
                except Exception as exc:
                    failed.append((name, f"{type(exc).__name__}: {exc}"))
                    self.msg_queue.put(
                        ("status", f"策略 {name} 运行失败: {exc}")
                    )

            chart_path = None
            rows = []
            if dfs:
                self.msg_queue.put(("status", "正在生成对比图与指标表 ..."))
                bt.__comparison__(dfs, names, cfg["SYMBOLS"])
                for name, df in zip(names, dfs):
                    sharpe, annual, mdd = bt.evaluation_no_fig(df)
                    rows.append((name, sharpe, annual, mdd))
                chart_path = str(
                    PROJECT_ROOT / "OUTPUT" / cfg["SYMBOLS"] / "comparison.png"
                )

            self.msg_queue.put(("done", rows, chart_path, failed))
        except Exception:
            self.msg_queue.put(("error", traceback.format_exc()))

    # ------------------------------------------------------------ 结果展示

    def _poll_queue(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                kind = msg[0]
                if kind == "status":
                    self.status_var.set(msg[1])
                elif kind == "done":
                    _, rows, chart_path, failed = msg
                    self._show_results(rows, chart_path, failed)
                    self.status_var.set(
                        f"完成: 成功 {len(rows)} 个策略"
                        + (f"，失败 {len(failed)} 个" if failed else "")
                    )
                    self._set_running(False)
                elif kind == "error":
                    title = msg[2] if len(msg) > 2 else "回测出错"
                    self.status_var.set("运行出错")
                    messagebox.showerror(title, msg[1])
                    self._set_running(False)
                    self._set_data_busy(False)
                elif kind == "tail":
                    messagebox.showinfo("最近 20 个交易日", msg[1])
                elif kind == "download_status":
                    self.status_var.set(msg[1])
                elif kind == "download_done":
                    _, count = msg
                    self._set_data_busy(False)
                    self._refresh_symbols()
                    self.status_var.set(f"下载并清洗完成: {count} 只标的")
                    self.var_edd.set(self._last_data_date())
                    self.var_dl_start.set(self._next_data_date())
                    messagebox.showinfo(
                        "下载并清洗完成",
                        f"已按股票池下载 {count} 只标的并清洗合并到 DATA/。\n"
                        "提示: 清洗会重建每日文件，指标列可能被清空，\n"
                        "请回到本页重新计算指标，再进行回测。",
                    )
                elif kind == "clean_done":
                    _, count = msg
                    self._set_data_busy(False)
                    self._refresh_symbols()
                    self.status_var.set(f"清洗完成: {count} 个文件")
                    self.var_edd.set(self._last_data_date())
                    self.var_dl_start.set(self._next_data_date())
                    messagebox.showinfo(
                        "清洗完成",
                        f"已清洗 {count} 个原始文件并合并到 DATA/。\n"
                        "如需回测 MACD 相关策略，请重新计算指标。",
                    )
                elif kind == "macd_done":
                    _, selected = msg
                    self._set_data_busy(False)
                    self.status_var.set(f"指标计算完成: {', '.join(selected)}")
                    messagebox.showinfo(
                        "指标计算完成",
                        f"已为 {', '.join(selected)} 计算并写回 MACD/KDJ 指标列。\n"
                        "现在可以回到「回测」页运行 MACD 相关策略。",
                    )
        except queue.Empty:
            pass
        self.root.after(120, self._poll_queue)

    def _show_results(self, rows, chart_path, failed):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for name, sharpe, annual, mdd in rows:
            tag = "neg" if (isinstance(annual, float) and annual < 0) else ""
            self.tree.insert(
                "", "end",
                values=(
                    name,
                    self._fmt(sharpe, lambda v: f"{v:.4f}"),
                    self._fmt(annual, lambda v: f"{v:.2%}"),
                    self._fmt(mdd, lambda v: f"{v:.2%}"),
                ),
                tags=(tag,),
            )
        for name, reason in failed:
            self.tree.insert(
                "", "end",
                values=(name, "失败", reason, "—"),
                tags=("fail",),
            )

        if rows:
            self._show_chart(chart_path)
        else:
            self.chart_label.configure(image="", text="没有策略运行成功，无法生成对比图")

        if failed:
            detail = "\n".join(f"• {n}: {r}" for n, r in failed)
            messagebox.showwarning("部分策略运行失败", detail)

    @staticmethod
    def _fmt(value, formatter):
        """非有限数值(如策略期间无交易产生的 nan)显示为 —"""
        try:
            if math.isnan(value) or math.isinf(value):
                return "—"
        except TypeError:
            pass
        return formatter(value)

    def _show_chart(self, path):
        if Image is None or ImageTk is None:
            self.chart_label.configure(image="", text="缺少 Pillow，无法预览图片")
            return
        try:
            resample = getattr(Image, "Resampling", Image).LANCZOS
            img = Image.open(path)
            img.thumbnail((920, 500), resample)
            self._tk_img = ImageTk.PhotoImage(img)
            self.chart_label.configure(image=self._tk_img, text="")
        except Exception:
            self.chart_label.configure(image="", text="对比图加载失败")


def main():
    # 控制台编码兜底，避免打印 emoji/特殊字符时因 GBK 编码报错
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass

    root = tk.Tk()
    BacktestApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
