# tag - sports_{match_key}
# category_id
# video
# preview (static) image
# brand campaign id
# share text

from dotenv import load_dotenv
from datetime import datetime
from pathlib import Path
from pprint import pprint
import requests
# import curlify
# import json
import base64
import os

class UploadWrapper:
    def __init__(self) -> None:
        load_dotenv()
        self.upload_url = 'https://internal-dashboard-api.bobbleapp.asia/v4/internal/suggestionDrawerContent'
        self.header = {
            "Authority": "internal-dashboard-api.bobbleapp.asia",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Authorization": f"Bearer {os.environ['BEARER'].strip()}",
            # "Authorization": f"Bearer AUTH_TOKEN",
            "Content-Type": "application/json"
        }
        # print(self.header)
        self.aspect_ratio = 0.5625
        self.session = UploadWrapper.get_session()
        # self.session.headers = self.header
        
    @staticmethod
    def convert_to_base64(filepath:Path):
        with filepath.open('rb') as f:
            encoded_image = base64.b64encode(f.read()).decode('utf-8')
        # encoded_image = base64.b64encode(open(str(filepath), "rb").read()).decode('utf-8')
        return encoded_image
    
    @staticmethod
    def get_session(proxies=None):
        """
        Creates a session
        @param proxies: dict of proxy urls
        @returns: requests.Session object
        """
        session = requests.session()
        if proxies:
            session.proxies = proxies
        return session
    
    def convert_to_payload(
        self,
        clip_path:Path,
        preview_path:Path,
        share_text:str,
        brand_campaign_id:int,
        category_id:int,
        tags:list[str]
    ):
        formatted_tags = [{"tags": tag} for tag in tags]
        image_base64 = UploadWrapper.convert_to_base64(preview_path)
        asset_base64 = UploadWrapper.convert_to_base64(clip_path)
        # image_base64 = 'IMAGE_BASE64'
        # asset_base64 = 'ASSET_BASE64'
        payload = {
            "shareText": share_text,
            "brandCampaignId": brand_campaign_id,
            "imageFile": "data:image/webp;base64," + image_base64,
            "shareAssetFile":"data:video/mp4;base64," + asset_base64,
            # "imageFile": None,
            # "shareAssetFile": None,
            "aspectRatio": self.aspect_ratio,
            "mapping": [
                {
                    "suggestionDrawerCategoryID": category_id
                }
            ],
            "tags": formatted_tags,
            "publishedAt": datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
            # "imageFile": "data:image/webp;base64," + UploadWrapper.convert_to_base64(preview_path),
            # "shareAssetFile": "data:video/mp4;base64," + UploadWrapper.convert_to_base64(clip_path),
        }
        # with open('response/payload.json', 'w', encoding='utf-8') as f:
        # payload_str = json.dumps(payload)
        # payload = json.loads(payload_str)
        #     # payload = json.dumps(payload)
        # pprint(payload)
        print(type(payload))
        # aa
        # payload = {
        #     "aspectRatio": 0.5625,
        #     "brandCampaignId": 1,
        #     "imageFile": "data:image/webp;base64," + image_base64,
        #     "shareAssetFile":"data:video/mp4;base64," + asset_base64,
        #     "mapping": [
        #         {
        #             "suggestionDrawerCategoryID": 31
        #         }
        #     ],
        #     "shareText": "Follow LaLiga matches on Bobble AI Keyboard to get latest highlights, videos and memes!",
        #     "tags": [
        #         {
        #             "tags": "sports_2209002"
        #         }
        #     ]
        # }
        # pprint(payload)
        # aa
        return payload

    def upload_to_bucket(self, payload):
        # requests post
        response = self.session.post(
            self.upload_url,
            json=payload,
            headers=self.header
        ).json()
        return response['message'].split()[-1], response['status']=='success'
    


if __name__ == '__main__':
    clip_path = Path('data\\220900\highlights\\220900\clips\\1710899319-1712800119.mp4')
    preview_path = Path('data\\220900\highlights\\220900\preview\\1710899319-1712800119.webp')
    share_text = 'Follow LaLiga matches on Bobble AI Keyboard to get latest highlights, videos and memes!'
    brand_campaign_id = 1
    category_id = 32
    tags = ['sports_2209002', 'trending'] # sports_<MATCH_KEY>

    api = UploadWrapper()
    payload = api.convert_to_payload(
        clip_path,
        preview_path,
        share_text,
        brand_campaign_id,
        category_id,
        tags
    )
    response = api.upload_to_bucket(payload)
    # with open('response/curl-request-upload.sh', 'w') as f:
    #     f.write(curlify.to_curl(response.request))
    print(response.content, response.status_code)
    # UploadWrapper.convert_to_base64(Path)