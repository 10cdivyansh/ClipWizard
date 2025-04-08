try:
    from wrapper.base import BaseGameApi
except:
    from base import BaseGameApi
from datetime import datetime
from pathlib import Path
import pycricket
import requests
import logging
import json
import time
import sys
import os

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger(__name__)


class CricketApi(BaseGameApi):
    def __init__(self, config, response_save_dir=Path('response', 'cricket')) -> None:
        super().__init__()
        self.api_path = 'https://api.sports.roanuz.com/v5/'
        self.config = config
        token_path = Path(self.config['api']['tokenDir']) / self.config['api']['tokenFile']
        with token_path.open('w'):
            pass
        self.storage_handler = pycricket.RcaFileStorageHandler(
            path=self.config['api']['tokenDir'].rstrip(os.path.sep)+os.path.sep, 
            name=self.config['api']['tokenFile']
        )
        self.PROJECT_KEY = os.environ['CRICKET_PROJECT_KEY']
        self.API_KEY = os.environ['CRICKET_API_KEY']
        # self.storage_handler.set_value('rs_token', 'v5sRS_P_1371795950384844803s13048159217662463106')
        # self.storage_handler.set_value('expires', 1712044119.773453)
        self.authenticate()
        self.response_save_dir = response_save_dir
        self.response_save_dir.mkdir(exist_ok=True, parents=True)

    def get_response(self, url, params={}, headers={}, method="get"):
        """
        It will return json response based on given url, params and methods.
        Arg:    
           params: 'dictionary'
           url: 'url' format
           method: default 'get', support method 'post' 
        Return:
           json data    
        """
        if method == "post":
            response = requests.post(url, json=params, headers=headers)
            response_data = response.json()
        else:
            response = requests.get(url, json=params, headers=headers)
            response_data = response.json()
        # logger.info(f"Response: {response_data}")
            
        if not response_data['http_status_code'] == self.SUCCESS_CODE:
            if "status_msg" in response_data:
                logger.error("Bad response: " + response_data['status_msg'])
            else:
                logger.error("Some thing went wrong, please check your " + \
                             "request params Example: card_type and date")
        return response_data
    
    def authenticate(self):
        if not self.storage_handler.has_value('rs_token'):
            params = {}
            params["api_key"] = self.API_KEY
            auth_url = self.api_path + f"core/{self.PROJECT_KEY}/auth/"
            response = self.get_response(auth_url, params, method="post")
            if not response['error']:
                self.storage_handler.set_value("rs_token", response['data']['token'])
                self.storage_handler.set_value("expires", response['data']['expires'])
                logger.info('Getting new access token')
            else:
                msg = "Error getting access_token, " + \
                      "please verify your access_key, secret_key and app_id"
                logger.error(msg)
                raise Exception("Auth Failed, please check your access details")
    
    def get_active_token(self):
        """
        Getting the valid access token.

           Access token expires every 24 hours, It will expires then it will
           generate a new token.
        Return:
           active access token 
        """
        expire_time = self.storage_handler.has_value("expires")
        access_token = self.storage_handler.has_value("rs_token")
        if expire_time and access_token:
            expire_time = self.storage_handler.get_value("expires")
            if not datetime.now() < datetime.fromtimestamp(float(expire_time)):
                self.storage_handler.delete_value("rs_token")
                self.storage_handler.delete_value("expires")
                logger.info('Access token expired, going to get new token')
                self.authenticate()
            else:
                logger.info('Access token not expired yet')
        else:
            logger.info('Access token not found. Getting a new one...')
            self.authenticate()
        return self.storage_handler.get_value("rs_token")

    def get_tournament_data(self, tournament_key):
        url = self.api_path + f'cricket/{self.PROJECT_KEY}/tournament/{tournament_key}/'
        header = {}
        header['rs-token'] = self.get_active_token()
        response = self.get_response(url, headers=header, method="get")
        return response

    def get_match(self, match_key):
        url = self.api_path + f'cricket/{self.PROJECT_KEY}/match/{match_key}/'
        header = {}
        header['rs-token'] = self.get_active_token()
        response = self.get_response(url, headers=header, method="get")
        return response
    
    def get_tournament_fixtures(self, tournament_key):
        url = self.api_path + f'cricket/{self.PROJECT_KEY}/tournament/{tournament_key}/fixtures/'
        header = {}
        header['rs-token'] = self.get_active_token()
        response = self.get_response(url, headers=header, method="get")
        return response

    def get_live_match_feed_generator(self, match_key, save=False, max_retries=5):
        prev_response = {}
        processed_flag = False
        num_retries = 0
        timeline_minutes_returned = []
        while True:
            response = self.get_match(match_key=match_key)
            logger.info('Hit API')
            status_code = response['http_status_code']
            if status_code == self.SUCCESS_CODE:
                if save and response != prev_response:
                    save_path = self.response_save_dir / f'match-{match_key}.json'
                    CricketApi.write_json_to_file(response, save_path)
                    prev_response = response
                    num_retries = 0
                timelines = response['data']['play']['related_balls'].values()
                if timelines and len(timelines) != 0:
                    for timeline in timelines:
                        if timeline['entry_time'] not in timeline_minutes_returned:
                            processed_flag = True
                            timeline_minutes_returned.append(timeline['entry_time'])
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
            
    def get_live_match_feed(self, save=False):
        prev_response = {}
        # processed_flag = False
        # num_retries = 0
        # timeline_minutes_returned = []
        # timelines = []
        while True:
            response = self.get_match(match_key=self.config['matchKey'])
            logger.info('Hit API at: ' + str(time.time()))
            save_path = self.response_save_dir / f"match-{self.config['matchKey']}.json"
            # with save_path.open(encoding='utf-8') as f:
            #     response = json.load(f)
            # logger.info('Hit API at: ' + str(time.time()))
            status_code = response['http_status_code']
            if status_code == self.SUCCESS_CODE:
                if save and response != prev_response:
                    CricketApi.write_json_to_file(response, save_path)
                    prev_response = response
                try:
                    timelines = list(response['data']['play']['related_balls'].items())
                except:
                    return [], status_code, None
                match_status = response['data']['status'] != 'completed' # true if ongoing, false if completed
                return timelines, status_code, match_status
            else:
                return [], status_code, None
            


if __name__ == '__main__':
    import yaml
    with open('config-test.yaml') as f:
        config = yaml.safe_load(f)
    print(config)
    api = CricketApi(config=config)
    token = api.get_active_token()
    print('********', token)
    # tournament_key = 'a-rz--cricket--bcci--iplt20--2024-XC10'
    # response = api.get_tournament_fixtures(tournament_key)
    # response = api.get_tournament_data(tournament_key)
    # print(matches_response)
    match_keys = [
        "a-rz--cricket--fy1772569436092530722",
        "a-rz--cricket--wM1772569437132718115",
        "a-rz--cricket--WG1772569438202265636",
        "a-rz--cricket--hL1772569439271813157",
        "a-rz--cricket--cs1772569440328777766",
        "a-rz--cricket--Sz1772569441360576551",
        "a-rz--cricket--lq1772569442388181032",
        "a-rz--cricket--4I1772569443466117161",
        "a-rz--cricket--Di1772569444497915946",
        "a-rz--cricket--Dz1772569445567463467",
        "a-rz--cricket--vx1772569446611845164",
        "a-rz--cricket--Qo1772569447626866733",
        "a-rz--cricket--s51772569448658665518",
        "a-rz--cricket--Vm1772569449765961775",
        "a-rz--cricket--uU1772569450986504240",
        "a-rz--cricket--RL1772569452131549233",
        "a-rz--cricket--ga1772569453364674610",
        "a-rz--cricket--Pk1772569454434222131",
        "a-rz--cricket--4V1772569455486992436",
        "a-rz--cricket--R71772569456531374133",
        "a-rz--cricket--Sd1772569457554784310",
        "a-rz--cricket--Ou1772569458636914743",
        "a-rz--cricket--dQ1772569460285276216",
        "a-rz--cricket--PC1772569461312880697",
        "a-rz--cricket--3v1772569462348873786",
        "a-rz--cricket--yL1772569463380672571",
        "a-rz--cricket--1R1772569464408277052",
        "a-rz--cricket--Fd1772569465419104317",
        "a-rz--cricket--d81772569466455097406"
    ]
    # match_key = "a-rz--cricket--BR1772569434989428769"
    final_data = []
    for match_key in match_keys:
        response = api.get_match(match_key)
        final_data.append({
            'key': response['data']['key'],
            'name': response['data']['name'],
            'sub_title': response['data']['sub_title'],
            'start_at': response['data']['start_at']
        })
        print(match_key)
    with open('response\cricket\ipl-match-data-270424.json', 'w') as f:
        json.dump(final_data, f, indent=2)
    # timelines = api.get_live_match_feed(match_key, save=True)
    # for timeline in timelines:
    #     print(timeline)