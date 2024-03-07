from dotenv import load_dotenv
from zoneinfo import ZoneInfo
import pytz
from datetime import datetime
from pathlib import Path
import pyfootball
import json
import os


class BaseGameApi:
    def __init__(self) -> None:
        load_dotenv()
        self.handler = pyfootball.RfaStorageHandler()
        self.app = pyfootball.RfaApp(
            access_key=os.environ['ACCESS_KEY'],
            secret_key=os.environ['SECRET_KEY'],
            app_id=os.environ['APP_ID'],
            device_id=os.environ['DEVICE_ID'],
            store_handler=self.handler
        )
        # self.access_token = self.authorize()
        self.app.auth()
        self.SUCCESS_CODE = 200
        # self.timezone = pytz.timezone('Asia/Kolkata')
        # self.zoneinfo = ZoneInfo('Asia/Kolkata')
    
    # def authorize(self):
    #     response = self.app.auth()
    #     print(response)
    #     return response['auth']['access_token']
    
    @staticmethod
    def write_json_to_file(data:dict, save_path:Path):
        with save_path.open('w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    
    @staticmethod
    def gmt_to_ist(gmt_time:datetime):
        if isinstance(gmt_time, str):
            pytz.timezone
            gmt_time = datetime.strptime(gmt_time, '%Y-%m-%dT%H:%M:%S')
        gmt_time = pytz.timezone('GMT').localize(gmt_time)
        ist_time = gmt_time.astimezone(pytz.timezone('Asia/Kolkata')).strftime('%Y-%m-%d %H:%M:%S')
        return ist_time

    def get_match_id_from_teams(self, teamA, teamB):
        pass

    def get_live_commentary(self):
        pass