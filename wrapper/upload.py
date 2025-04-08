# tag - sports_{match_key}
# category_id
# video
# preview (static) image
# brand campaign id
# share text

from dotenv import load_dotenv
from datetime import datetime
from pathlib import Path
# from pprint import pprint
import requests
# import curlify
import json
import base64
import os
from datetime import datetime


class UploadWrapper:
    def __init__(self, config) -> None:
        load_dotenv()
        self.config = config
        self.bobble_upload_url = self.config['upload']['bobble']['endpoint']
        self.mint_upload_url = self.config['upload']['mint']['endpoint']
        # print(self.header)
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
        tags:list[str],
        aspect_ratio:float,
        min_app_version:int=None,
        enable_share_text:bool=None
    ):
        formatted_tags = [{"tags": tag} for tag in tags]
        image_base64 = UploadWrapper.convert_to_base64(preview_path)
        asset_base64 = UploadWrapper.convert_to_base64(clip_path)
        payload = {
                    "shareText": share_text,
                    "brandCampaignId": brand_campaign_id,
                    "imageFile": "data:image/webp;base64," + image_base64,
                    "shareAssetFile":"data:video/mp4;base64," + asset_base64,
                    "aspectRatio": aspect_ratio,
                    "isWatermarkEnabled": True,
                    "mapping": [
                        {
                            "suggestionDrawerCategoryID": category_id
                        }
                    ],
                    "tags": formatted_tags,
                    'isAssetProcessingEnabled': False,
                    "publishedAt": datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
                }
        if min_app_version:
            payload['minAppVersion'] = min_app_version
        if enable_share_text:
            payload['enableShareText'] = enable_share_text
        return payload



    def upload_to_bucket(self, payload, platform):
        assert platform in ['bobble', 'mint'], ValueError(f'Invalid platform found: {platform}')
        
        if platform == 'bobble':
            header = {
                "Authority": self.config['upload']['bobble']['authHeader'],
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                "Authorization": f"Bearer {os.environ['BOBBLE_BEARER'].strip()}",
                "Content-Type": "application/json"
            }
            
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            log_filename = f"upload_log_{timestamp}.txt"

            try:
                response = self.session.post(
                    self.bobble_upload_url,
                    json=payload,
                    headers=header
                ).json()

                success = response.get('status') == 'success'
                message = response.get('message', 'No message').split()[-1] if success else "Upload Failed"

                # Save details to a file
                log_data = {
                    "timestamp": timestamp,
                    "payload": payload,
                    "headers": header,
                    "response": response
                }

                # with open(log_filename, "w") as f:
                #     f.write(json.dumps(log_data, indent=4))

                return message, success

            except Exception as e:
                print(f'Error in upload: {e}')

                # Log the error
                with open(log_filename, "w") as f:
                    f.write(json.dumps({
                        "timestamp": timestamp,
                        "error": str(e),
                        "payload": payload,
                        "headers": header
                    }, indent=4))

                return None, False
        else:
            header = {
                "Authority": self.config['upload']['mint']['authHeader'],
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                "Authorization": f"Bearer {os.environ['MINT_BEARER'].strip()}",
                "Content-Type": "application/json"
            }
            # requests post
            # print(payload)
            response = self.session.post(
                self.mint_upload_url,
                json=payload,
                headers=header
            ).json()
            # print(response)
            try:
                return '', response['status']=='success'
            except:
                return 'Error in upload', False
    


if __name__ == '__main__':
    import yaml
    with open('config.yaml') as f:
        config = yaml.safe_load(f)
    print(config)
    api = UploadWrapper()
    # platform = 'mint'
    share_text = config['upload']['bobble']['shareText']
    category_id = config['upload']['bobble']['categoryId']
    tags = ['sports_a-rz--cricket--RD1772569428203044891'] # sports_<MATCH_KEY>
    if config['upload']['bobble']['isTrending']:
        tags.append('trending')
    brand_campaign_id = None
    aspect_ratio = config['upload']['bobble']['aspectRatio']
    # minAppVersion = int(config['upload']['minAppVersion'])
    # enableShareText = config['upload']['enableShareText']

    preview_dir = Path('data\\a-rz--cricket--Dz1772569445567463467\highlights\\a-rz--cricket--Dz1772569445567463467\preview')
    clips_dir = Path('data\\a-rz--cricket--Dz1772569445567463467\highlights\\a-rz--cricket--Dz1772569445567463467\clips')
    preview_paths = preview_dir.rglob('*.webp')

    # for preview_path in preview_paths:
        # if preview_path.name == '1713621684-1713621700.webp':
        #     continue
    clip_path = Path('C:\SimulatedD\Bobble\highlight-detection\data\\1675476374334345249\highlights\\1675476374334345249\clips\\1715956188-1715956223.mp4')
    preview_path = Path('C:\SimulatedD\Bobble\highlight-detection\data\\1675476374334345249\highlights\\1675476374334345249\preview\\1715956188-1715956223.webp')
    # clip_path = clips_dir / preview_path.with_suffix('.mp4').name
    # print(preview_path, clip_path)
    # break
    payload = api.convert_to_payload(
        clip_path,
        preview_path,
        share_text,
        brand_campaign_id,
        category_id,
        tags,
        aspect_ratio=aspect_ratio,
        # min_app_version=minAppVersion,
        # enable_share_text=enableShareText
    )
    response, flag = api.upload_to_bucket(payload)
    # with open('response/curl-request-upload.sh', 'w') as f:
    #     f.write(curlify.to_curl(response.request))
    # print(preview_path.stem, flag)
    # print(response.text, response.status_code)
    # UploadWrapper.convert_to_base64(Path)
