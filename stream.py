from datetime import datetime
import obsws_python as obs
from pathlib import Path
import subprocess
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
        config,
        recordings_dir='screen-recordings'
    ) -> None:
        self.config = config
        self.host = self.config['stream']['connection']['host']
        self.port = self.config['stream']['connection']['port']
        self.password = self.config['stream']['connection']['password']
        self.timeout = self.config['stream']['connection']['timeout']
        self.recordings_dir = recordings_dir
        # os.makedirs(self.recordings_dir, exist_ok=True)
        self.scene_name = self.config['stream']['recording']['sceneName']
        self.source_name = self.config['stream']['recording']['sourceName']
        self.url = self.config['stream']['recording']['sourceUrl']
        self.client = (
            obs.ReqClient(host=self.host, port=self.port, password=self.password, timeout=self.timeout)
        )
        resp = self.client.get_version()
        version = float(resp.obs_web_socket_version[:-2])
        assert version >= 5.3, f'Current version: {version}'
        self.set_video_settings()
        logger.info('Video settings set')
        self.set_scene()
        logger.info('Scene set')
        if self.config['stream']['connection']['host'] == 'localhost':
            self.client.set_record_directory(os.path.abspath(self.recordings_dir))
        else:
            os.makedirs(self.recordings_dir.replace(config['projectDir'], '').replace('\\','/').lstrip('/'), exist_ok=True)
            self.client.set_record_directory(self.recordings_dir)
        logger.info(f'Recording dir set to {self.recordings_dir}')

    def set_video_settings(self):
        # settings = {
        #     'base_height': 720, 
        #     'base_width': 1280, 
        #     'denominator': 1001, 
        #     'numerator': 24000, 
        #     'output_height': 720, 
        #     'output_width': 1280
        # }
        self.client.set_video_settings(
            self.config['stream']['settings']['numerator'],
            self.config['stream']['settings']['denominator'],
            self.config['stream']['settings']['baseWidth'],
            self.config['stream']['settings']['baseHeight'],
            self.config['stream']['settings']['outputWidth'],
            self.config['stream']['settings']['outputHeight']
        )

    def set_scene(self):
        input_settings = {
            'url':self.url, 
            'width':self.config['stream']['settings']['inputWidth'], 
            'height':self.config['stream']['settings']['inputHeight'],
            'reroute_audio': self.config['stream']['settings']['rerouteAudio']
        }
        self.client.set_input_mute(name='Mic/Aux', muted=True)
        self.client.set_input_mute(name='Desktop Audio', muted=True)
        scene_names = [
            scene_dict['sceneName'] for scene_dict in self.client.get_scene_list().__dict__['scenes']
        ]
        if self.scene_name not in scene_names:
            self.client.create_scene(self.scene_name)
        source_names = [
            item_dict['sourceName'] for item_dict in self.client.get_scene_item_list(self.scene_name).__dict__['scene_items']
        ]
        if self.source_name not in source_names:
            self.client.create_input(
                sceneName=self.scene_name, 
                inputName=self.source_name, 
                inputKind='browser_source', 
                inputSettings=input_settings, 
                sceneItemEnabled=True
            )
        self.client.set_input_settings(self.source_name, input_settings, False)
        source_id = self.client.get_scene_item_id(self.scene_name, self.source_name).scene_item_id
        transform = self.client.get_scene_item_transform(self.scene_name, source_id)
        key = None
        if 'youtu.be' in self.url or 'youtube' in self.url:
            key = 'youtube'
        elif 'jiocinema' in self.url:
            key = 'jiocinema'
        elif 'hotstar' in self.url:
            key = 'hotstar'
        if not key:
            raise ValueError(f'Invalid source provided: {self.url}')
        transform.scene_item_transform['cropLeft'] = self.config['stream']['transform'][key]['cropLeft']
        transform.scene_item_transform['cropRight'] = self.config['stream']['transform'][key]['cropRight']
        transform.scene_item_transform['cropTop'] = self.config['stream']['transform'][key]['cropTop']
        transform.scene_item_transform['cropBottom'] = self.config['stream']['transform'][key]['cropBottom']
        transform.scene_item_transform['boundsWidth'] = self.config['stream']['transform'][key]['boundsWidth']
        transform.scene_item_transform['boundsHeight'] = self.config['stream']['transform'][key]['boundsHeight']
        transform.scene_item_transform['boundsType'] = self.config['stream']['transform'][key]['boundsType']
        self.client.set_current_program_scene(self.scene_name)
        self.client.set_scene_item_transform(self.scene_name, source_id, transform.scene_item_transform)

    def get_latest_recording(self):
        files = glob.glob(os.path.join(self.recordings_dir, '*.mp4'))
        latest_file = max(files, key=os.path.getctime)
        return latest_file

    def record(self, filename:str=None, rerun=False) -> str:
        if filename:
            self.client.set_profile_parameter('Output', 'FilenameFormatting', filename.replace('.mp4', ''))
        else:
            self.client.set_profile_parameter('Output', 'FilenameFormatting', str(int(datetime.now().timestamp())))
        self.client.start_record()
        time.sleep(self.config['stream']['recording']['recordingDuration'] + 1)
        response = self.client.stop_record()
        # refresh
        if self.config['stream']['recording']['refreshAfterRecording']:
            self.client.press_input_properties_button(self.source_name, 'refreshnocache')
        filepath = response.output_path
        if rerun:
            filepath = os.path.relpath(filepath.replace('\\', '/'), self.config['projectDir'].replace('\\', '/'))
            new_filepath = filepath.replace('.mp4', '-rewrite.mp4')
            # new_filepath = os.path.relpath(new_filepath.replace('\\', '/'), self.config['projectDir'].replace('\\', '/'))
            command = [
                'ffmpeg',
                '-hide_banner',
                '-loglevel',
                'error',
                '-i',
                filepath,
                '-c',
                'copy',
                '-n',
                new_filepath
            ]
            subprocess.run(command)
            # os.remove(filepath)
            # os.rename(new_filepath, filepath)
            logger.info(f'Rewritten recording for: {os.path.basename(filepath)}')
            filepath = new_filepath
        time.sleep(1) # buffer
        return filepath



if __name__ == '__main__':
    import yaml
    with open('config.yaml') as f:
        config = yaml.safe_load(f)
    print(config)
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
        config=config,
        recordings_dir='data\\test\\recordings'
    )
    for _ in range(5):
        filepath = stream_obj.record()
        print(filepath)