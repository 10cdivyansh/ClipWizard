try:
    from wrapper.base import BaseGameApi
except:
    from base import BaseGameApi
from pathlib import Path
import pyfootball
import logging
import time
import sys
import os

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger(__name__)

"""
Flow:
    1. Get tournament key from https://footballapi.com/docs/Core-API/Recent-Tournament-API/ for given tournament (fifa, la liga, etc)
    2. Use tournament key to get round key from https://footballapi.com/docs/Core-API/Tournament-API/ for given date
    3. Use tournament key and round key to get to get match key from https://footballapi.com/docs/Core-API/Tournament-Round-API/  for given teams
    4. Use match key to get live feed from https://footballapi.com/docs/Core-API/Match-API/
"""

class FootballApi(BaseGameApi):
    def __init__(self, response_save_dir=Path('response', 'football')) -> None:
        super().__init__()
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
        self.response_save_dir = response_save_dir
        self.response_save_dir.mkdir(exist_ok=True, parents=True)
    
    def get_recent_tournaments_data(self, save=False):
        response = self.app.get_recent_tournaments()
        status_code = response['status_code']
        if status_code == self.SUCCESS_CODE:
            save_path = self.response_save_dir / 'recent_tournaments.json'
            if save:
                FootballApi.write_json_to_file(response, save_path)
        return response, status_code
    
    @staticmethod
    def get_tournament_key_from_name(tournaments_dict, tournament_short_code, return_response=False):
        tournament_key = None
        tournament_response = None
        for item in tournaments_dict:
            if item['competition']['short_name'] == tournament_short_code:
                tournament_key = item['key']
                if return_response:
                    tournament_response = item
                break
        if return_response:
            return tournament_key, tournament_response
        return tournament_key        
    
    def get_tournament_data(self, tournament_key, save=False, tournament_short_code=None):
        response = self.app.get_tournament(tournament_key=tournament_key)
        status_code = response['status_code']
        if status_code == self.SUCCESS_CODE:
            if save:
                assert tournament_short_code, ValueError('tournament_short_code must be provided if save is set to True')
                save_dir:Path = self.response_save_dir / tournament_short_code
                save_dir.mkdir(exist_ok=True, parents=True)
                save_path = save_dir / f'tournament.json'
                FootballApi.write_json_to_file(response, save_path)
        return response, status_code
    
    def get_live_tournament_data(self, tournament_key, save=False, tournament_short_code=None):
        url = f'https://api.footballapi.com/v1/tournament/{tournament_key}/matches/'
        response = self.app.get_response(url)
        status_code = response['status_code']
        if status_code == self.SUCCESS_CODE:
            if save:
                assert tournament_short_code, ValueError('tournament_short_code must be provided if save is set to True')
                save_dir:Path = self.response_save_dir / tournament_short_code
                save_dir.mkdir(exist_ok=True, parents=True)
                save_path = save_dir / f'tournament-live-matches.json'
                FootballApi.write_json_to_file(response, save_path)
        return response, status_code
    
    def get_match_feed(self, match_key, save=False, tournament_short_code=None, match_short_code=None):
        response = self.app.get_match(match_key=match_key)
        status_code = response['status_code']
        if status_code == self.SUCCESS_CODE:
            if save:
                assert match_short_code and tournament_short_code, ValueError('short codes must be provided if save is set to True')
                save_dir:Path = self.response_save_dir / tournament_short_code / match_short_code
                save_dir.mkdir(exist_ok=True, parents=True)
                save_path = save_dir / f'match.json'
                FootballApi.write_json_to_file(response, save_path)
        return response, status_code
    # CALL THIS! make it an async call? generator?
    
    def get_live_match_feed(self, match_key, save=False, tournament_short_code=None, match_short_code=None, max_retries=5):
        prev_response = {}
        processed_flag = False
        num_retries = 0
        timeline_minutes_returned = []
        while True:
            response = self.app.get_match(match_key=match_key)
            logger.info('Hit API')
            status_code = response['status_code']
            if status_code == self.SUCCESS_CODE:
                if save and response != prev_response:
                    # assert match_short_code and tournament_short_code, ValueError('short codes must be provided if save is set to True')
                    # teamA = response['teams'][response['teams'].keys()[0]]['code']
                    # teamB = response['teams'][response['teams'].keys()[1]]['code']
                    # match_short_code = f'{teamA} vs {teamB}'
                    # tournament_short_code = response['data']['match']['tournament']['name']
                    # save_dir:Path = self.response_save_dir / tournament_short_code / match_short_code
                    # save_dir.mkdir(exist_ok=True, parents=True)
                    save_path = self.response_save_dir / f'match.json'
                    FootballApi.write_json_to_file(response, save_path)
                    prev_response = response
                    num_retries = 0
                # if response['data']['match']['status'] == 'not_started':
                #     print(response['data']['match']['start']['timestamp'], int(datetime.now().timestamp()))
                #     pause_sec = response['data']['match']['start']['timestamp'] - int(datetime.now().timestamp()) 
                #     if pause_sec > 0:
                #         logger.info(f'Match not started yet. Pausing for {pause_sec} seconds...')
                #         time.sleep(pause_sec)
                #         continue
                timelines = response['data']['timeline']
                if timelines and len(timelines) != 0:
                    for timeline in timelines:
                        if timeline['time']['minute'] not in timeline_minutes_returned:
                            processed_flag = True
                            timeline_minutes_returned.append(timeline['time']['minute'])
                            yield timeline
                if not processed_flag:
                    logger.info('No update in API response.')
                    num_retries += 1
                    if num_retries == max_retries:
                        break
                processed_flag = False
                time.sleep(60)
            else:
                return response, status_code
        

    def get_match_id_from_teams(self, teamA, teamB, match_date):
        '''
        match_date: in format of YYYY-MM
        '''
        # response = self.app.get_recent_tournaments()
        
        # tournament_key = '1673589808179580929'
        # url = f'https://api.footballapi.com/v1/tournament/{tournament_key}/matches/'
        # response = self.app.get_response(url)
        
        # round_key = '1673592173540544516'
        # round_detail_url = f'https://api.footballapi.com/v1/tournament/{tournament_key}/round-detail/{round_key}/'
        # response = self.app.get_response(round_detail_url)
        
        # match_key = '1675452824412098573'
        # response = self.app.get_match(match_key=match_key)

        response = self.app.get_tournament_team(tournament_key='1673589808179580929', team_key='1024500836753084417')
        print(response)