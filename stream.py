import obsws_python as obs
import time
import glob
import os


class Streamer:
    def __init__(self) -> None:
        self.host = 'localhost'
        self.port = 4455
        self.password = '3ITud3yzXGTATaxI'
        self.timeout = 3
        self.recordings_dir = 'screen-recordings'
        self.scene_name = 'highlight'
        self.client = (
            obs.ReqClient(host=self.host, port=self.port, password=self.password, timeout=3)
        )
        self.set_scene()

    def set_scene(self):
        self.client.set_input_mute(name='Mic/Aux', muted=True)
        self.client.set_current_program_scene(self.scene_name)

    def get_latest_recording(self):
        files = glob.glob(os.path.join(self.recordings_dir, '*.mp4'))
        latest_file = max(files, key=os.path.getctime)
        return latest_file

    def record(self, interval=10) -> str:
        self.client.start_record()
        time.sleep(interval)
        self.client.stop_record()
        filepath = self.get_latest_recording()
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
    stream_obj = Streamer()
    for _ in range(1):
        filepath = stream_obj.record(interval=600)
        print(filepath)
        time.sleep(1)