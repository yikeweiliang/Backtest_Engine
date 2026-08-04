from pathlib import Path

import pandas as pd


def append_and_deduplicate(input_file, output_dir='.'):
    df_new = pd.read_csv(input_file)
    df_new['trade_date'] = pd.to_datetime(df_new['trade_date'])
    for date, group in df_new.groupby(df_new['trade_date'].dt.date):
        new_data = group[['symbol', 'open', 'high', 'low', 'close', 'volume']].copy()
        new_data = new_data.rename(columns={'close': 'price'})
        filename = f"DATA/{date}.csv"
        filepath = Path(output_dir) / filename
        if filepath.exists():
            existing_data = pd.read_csv(filepath)
            print(f"文件 {filename} 已存在，包含 {len(existing_data)} 条记录")
            combined = pd.concat([existing_data, new_data], ignore_index=True)
        else:
            print(f"文件 {filename} 不存在，创建新文件")
            combined = new_data
        combined = combined.sort_values('symbol').drop_duplicates(subset=['symbol'], keep='last')
        combined.to_csv(filepath, index=False)
        print(f"已更新: {filename}，当前包含 {len(combined)} 条记录")
        if filepath.exists():
            print(f"  新增记录: {len(new_data)} 条")
            for _, row in new_data.iterrows():
                print(f"    - {row['symbol']}: {row['price']}")


def clean_files(file_list, output_dir='.'):
    """对多个原始 CSV 依次执行清洗合并，写回 output_dir/DATA/ 下的每日文件"""
    for input_file in file_list:
        append_and_deduplicate(input_file, output_dir=output_dir)


if __name__ == "__main__":
    for symbol in ['510310.SH']:
        append_and_deduplicate(
            f'UNCLEANED/{symbol}_2022-03-03_to_2026-07-29.csv',
            output_dir='.',
        )


