import os
import pandas as pd

def delete(path, STD, EDD):
    for date in pd.date_range(STD, EDD):
        date_str = date.strftime('%Y-%m-%d')
        file_path = os.path.join(path,f'{date_str}.csv')
        if os.path.exists(file_path):
            os.remove(file_path)