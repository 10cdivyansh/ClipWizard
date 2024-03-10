from datetime import datetime
import obsws_python as obs
import logging
import time
import glob
import sys
import os

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger(__name__)


class Streamer:
    def __init__(self, recordings_dir='screen-recordings') -> None:
        self.host = 'localhost'
        self.port = 4455
        self.password = '3ITud3yzXGTATaxI'
        self.timeout = 3
        self.recordings_dir = recordings_dir
        os.makedirs(self.recordings_dir, exist_ok=True)
        self.scene_name = 'highlight'
        self.client = (
            obs.ReqClient(host=self.host, port=self.port, password=self.password, timeout=3)
        )
        resp = self.client.get_version()
        assert float(resp.obs_web_socket_version[:-2]) >= 5.3
        self.set_scene()
        logger.info('Scene set')
        # self.client.set_profile_parameter('Output', 'RecordingPath', os.path.abspath(self.recordings_dir))
        self.client.set_record_directory(os.path.abspath(self.recordings_dir))
        logger.info('Recording dir set')
        # print(self.client.get_profile_parameter('Output', 'RecordingPath'))
        # aaa
        # print('Set destination')

    def set_scene(self):
        self.client.set_input_mute(name='Mic/Aux', muted=True)
        self.client.set_input_mute(name='Desktop Audio', muted=True)
        self.client.set_current_program_scene(self.scene_name)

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
    stream_obj = Streamer(recordings_dir='data\\1709806907\\recordings')
    for _ in range(5):
        filepath = stream_obj.record(interval=10)
        print(filepath)
        # add to queue and process highlights
        time.sleep(1)