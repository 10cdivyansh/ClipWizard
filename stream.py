from datetime import datetime
import obsws_python as obs
from pathlib import Path
import logging
import time
import glob
import sys
import os

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger(__name__)


class Streamer:
    def __init__(
            self,
            source_url, 
            scene_name='sample-scene', 
            source_name='sample-source',
            recordings_dir='screen-recordings'
    ) -> None:
        self.host = 'localhost'
        self.port = 4455
        self.password = '3ITud3yzXGTATaxI'
        self.timeout = 3
        self.recordings_dir = recordings_dir
        os.makedirs(self.recordings_dir, exist_ok=True)
        self.scene_name = scene_name
        self.source_name = source_name
        self.url = source_url
        self.client = (
            obs.ReqClient(host=self.host, port=self.port, password=self.password, timeout=3)
        )
        resp = self.client.get_version()
        version = float(resp.obs_web_socket_version[:-2])
        assert version >= 5.3, f'Current version: {version}'
        self.set_video_settings()
        logger.info('Video settings set')
        self.set_scene()
        logger.info('Scene set')
        self.client.set_record_directory(os.path.abspath(self.recordings_dir))
        logger.info('Recording dir set')

    def set_video_settings(self):
        settings = {
            'base_height': 720, 
            'base_width': 1280, 
            'denominator': 1001, 
            'numerator': 24000, 
            'output_height': 720, 
            'output_width': 1280
        }
        self.client.set_video_settings(
            settings['numerator'],
            settings['denominator'],
            settings['base_width'],
            settings['base_height'],
            settings['output_width'],
            settings['output_height']
        )

    def set_scene(self):
        input_settings = {
            'url':self.url, 
            'width':1280, 
            'height':720,
            'reroute_audio': True
        }
        self.client.set_input_mute(name='Mic/Aux', muted=True)
        self.client.set_input_mute(name='Desktop Audio', muted=True)
        scene_names = [scene_dict['sceneName'] for scene_dict in self.client.get_scene_list().__dict__['scenes']]
        if self.scene_name not in scene_names:
            self.client.create_scene(self.scene_name)
        source_names = [item_dict['sourceName'] for item_dict in self.client.get_scene_item_list(self.scene_name).__dict__['scene_items']]
        if self.source_name not in source_names:
            self.client.create_input(sceneName=self.scene_name, inputName=self.source_name, inputKind='browser_source', 
                                     inputSettings=input_settings, sceneItemEnabled=True)
            # self.client.create_input(sceneName=self.scene_name, inputName=self.source_name, inputKind='browser')
        self.client.set_input_settings(self.source_name, input_settings, False)
        source_id = self.client.get_scene_item_id(self.scene_name, self.source_name).scene_item_id
        transform = self.client.get_scene_item_transform(self.scene_name, source_id)
        if 'youtu.be' in self.url or 'youtube' in self.url:
            transform.scene_item_transform['cropLeft'] = 20
            transform.scene_item_transform['cropRight'] = 465
            transform.scene_item_transform['cropTop'] = 80
            transform.scene_item_transform['cropBottom'] = 195
            transform.scene_item_transform['boundsWidth'] = 1280
            transform.scene_item_transform['boundsHeight'] = 720
            transform.scene_item_transform['boundsType'] = 'OBS_BOUNDS_SCALE_TO_WIDTH'
        elif 'jiocinema' in self.url:
            transform.scene_item_transform['cropLeft'] = 185
            transform.scene_item_transform['cropRight'] = 180
            transform.scene_item_transform['cropTop'] = 5
            transform.scene_item_transform['cropBottom'] = 70
            transform.scene_item_transform['boundsWidth'] = 1280
            transform.scene_item_transform['boundsHeight'] = 720
            transform.scene_item_transform['boundsType'] = 'OBS_BOUNDS_SCALE_TO_WIDTH'
        self.client.set_current_program_scene(self.scene_name)
        # self.client.open_input_interact_dialog(self.source_name)
        # print(transform.scen)
        # self.client.
        self.client.set_scene_item_transform(self.scene_name, source_id, transform.scene_item_transform)

    def get_latest_recording(self):
        files = glob.glob(os.path.join(self.recordings_dir, '*.mp4'))
        latest_file = max(files, key=os.path.getctime)
        return latest_file

    def record(self, interval=10, filename:str=None) -> str:
        if filename:
            self.client.set_profile_parameter('Output', 'FilenameFormatting', filename.replace('.mp4', ''))
        else:
            self.client.set_profile_parameter('Output', 'FilenameFormatting', str(int(datetime.now().timestamp())))
        self.client.start_record()
        time.sleep(interval+1)
        response = self.client.stop_record()
        # filepath = self.get_latest_recording()
        filepath = response.output_path
        time.sleep(1)
        return filepath



if __name__ == '__main__':
    # port = 4455
    # password = '3ITud3yzXGTATaxI'

    # client = obs.ReqClient(host='localhost', port=port, password=password, timeout=3)
    # resp = client.get_version()
    # # Access its field as an attribute
    # print(f"OBS Version: {resp.obs_version}")

    # # SetCurrentProgramScene
    # client.set_current_program_scene("highlight")
    # client.start_record()
    # print('start')
    # time.sleep(10)
    # client.stop_record()
    # print('stop')
    stream_obj = Streamer(
        source_url='https://youtu.be/GrIOmtbyHNc?si=l0Qep95GpaidsXhR&t=416',
        scene_name='highlight-test',
        source_name='youtube',
        recordings_dir='data\\1709806907\\recordings')
    # for _ in range(5):
    #     filepath = stream_obj.record(interval=10)
    #     print(filepath)
    #     # add to queue and process highlights
    #     time.sleep(1)