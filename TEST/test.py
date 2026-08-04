import os
import pandas as pd



def __automatic_download__():
    from SUPPORT.DOWNLOAD import download_data_for_date
    list = os.listdir("DATA")

    last_day = sorted(list)[-1]
    start_date = pd.to_datetime(last_day.split(".")[0]) + pd.Timedelta(days=1)
    end_date = pd.to_datetime("today").strftime("%Y-%m-%d")
    download_data_for_date(start_date, end_date)

print(os.listdir("DATA"))

list = os.listdir("DATA")

last_day = sorted(list)[-1]

print(f"最后一天的文件是: {last_day}")


