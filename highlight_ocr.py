import os
os.environ["KMP_DUPLICATE_LIB_OK"]="TRUE"
from scenedetect import detect, ContentDetector
from moviepy.editor import VideoFileClip
from scipy.signal import butter, lfilter
from datetime import datetime, timedelta
from pathlib import Path
import noisereduce as nr
from PIL import Image
import pandas as pd
import numpy as np
import subprocess
import logging
import librosa
import easyocr
import json
import math
import time
import sys
import cv2
import os

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger(__name__)


class Video2Highlight:
    def __init__(self, clips_dir, config):
        self.config = config
        self.root_dir = clips_dir
        self.clip_width = self.config['highlight']['clipWidth']
        self.clip_height = self.config['highlight']['clipHeight']
        self.preview_width = self.config['highlight']['previewWidth']
        self.preview_height = self.config['highlight']['previewHeight']
        self.recording_width = self.config['stream']['settings']['inputWidth']
        self.recording_height = self.config['stream']['settings']['inputHeight']
        self.fps = self.config['stream']['settings']['numerator'] // self.config['stream']['settings']['denominator']
        self.audio_dir = self.root_dir / 'audio'
        self.audio_dir.mkdir(exist_ok=True, parents=True)
        self.ffmpeg_command = [
            'ffmpeg',
            '-hide_banner',
            '-loglevel',
            'error',
            '-ss',
            '{start_time}',
            '-to',
            '{end_time}',
            '-i',
            '{input_file}',
            '-c:v',
            f"{self.config['highlight']['videoCodec']}",
            '-vf',
            '{filter_string}',
            '-c:a',
            f"{self.config['highlight']['audioCodec']}",
            '{output_file}'
        ]
        self.reader = easyocr.Reader(['en'], gpu=True, verbose=True)
        self.video_counter = 0

    def get_audio_from_video(self, clip: VideoFileClip, audio_filepath: str):
        # clip = VideoFileClip(video_path)
        if not os.path.exists(audio_filepath):
            clip.audio.write_audiofile(audio_filepath, logger=None)
        # clip.close()
        y, sr = librosa.load(audio_filepath)
        return y, sr
    
    def get_audio_from_video_ffmpeg(self, path:str, audio_filepath:str):
        # if self.config['stream']['connection']['host'] == 'host.docker.internal':
            # audio_filepath = audio_filepath.replace('C:', '')
            # path = os.path.join
        command = [
            'ffmpeg',
            '-hide_banner',
            '-loglevel',
            'error',
            '-i',
            path,
            '-vn',
            '-acodec',
            'pcm_s16le',
            '-ac',
            '2',
            audio_filepath
        ]
        subprocess.run(command)
        y, sr = librosa.load(audio_filepath)
        return y, sr
    
    def butter_bandpass(self, lowcut, highcut, fs, order=5):
        nyq = 0.5 * fs
        low = lowcut / nyq
        high = highcut / nyq
        b, a = butter(order, [low, high], btype='band')
        return b, a

    # Function to apply bandpass filter to the audio signal
    def apply_bandpass_filter(self,audio_signal, lowcut, highcut, fs, order=5):
        b, a = self.butter_bandpass(lowcut, highcut, fs, order=order)
        filtered_signal = lfilter(b, a, audio_signal)
        return filtered_signal
    
    def filter_audio(self, audio, sr):
        # Define frequency range for audience cheers
        lowcut = 1000 # Adjust as needed
        highcut = 10000  # Adjust as needed
        filtered_signal = self.apply_bandpass_filter(audio, lowcut, highcut, sr)
        return filtered_signal

    def get_background_noise(self, y, sr):
        reduced_noise = nr.reduce_noise(y=y, sr=sr)
        # background_noise = y - reduced_noise
        return reduced_noise

    def detect_audio_event(self, audio, sr, lower_threshold_multiplier=2, frame_length=2048, hop_length=512):
        rmse = librosa.feature.rms(y=audio, frame_length=frame_length, hop_length=hop_length)[0]
        # Define a threshold for audio spike detection
        lower_threshold = 0.01 + np.mean(rmse) + (lower_threshold_multiplier * np.std(rmse))
        # Identify time frames with high audio energy (potential highlights)
        threshold_multiplier = (20 * np.mean(rmse)) + 2.6
        lower_threshold = np.mean(rmse) + (threshold_multiplier * np.std(rmse))
        high_energy_frames = np.where(rmse > lower_threshold)[0]
        # get values of high audio energy
        high_energy_rmse = rmse[np.where(rmse > lower_threshold)]
        # Convert frames to time
        time_frames = librosa.frames_to_time(high_energy_frames, sr=sr, hop_length=hop_length)
        # print(len(high_energy_frames), len(high_energy_rmse), len(time_frames))
        return time_frames, high_energy_rmse

    def get_scene_timestamps(self, video_path):
        scene_obj_list = detect(video_path, ContentDetector(), start_in_scene=True)
        # get timestamps as (start, end)
        timestamps = [
            (math.floor(scene[0].get_seconds()), math.floor(scene[1].get_seconds())) 
            for scene in scene_obj_list 
            if math.floor(scene[0].get_seconds()) != math.floor(scene[1].get_seconds())
        ]
        return timestamps
    
    @staticmethod
    def convert_second_to_timestamp(seconds):
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        seconds = seconds % 60
        # Return as a formatted string
        return f"{int(hours):02d}:{int(minutes):02d}:{int(seconds):02d}"

    def process_video_ffmpeg(
            self,
            input_filepath:Path,
            output_filepath:Path,
            start_sec,
            end_sec,
            center_crop=False
        ):
        filter_string = ''
        # crop
        if center_crop:
            crop_width = int(self.recording_height * (9/16))
            x = (self.recording_width - crop_width) // 2
            y = 0
            filter_string += f'crop={crop_width}:{self.recording_height}:{x}:{y},'
        # resize
        filter_string += f'scale={self.clip_width}:{self.clip_height},'
        # uniform fps
        filter_string += f'fps={self.fps}'
        # final command
        command_str = ' '.join(self.ffmpeg_command)
        command_str = command_str.format(
            start_time=Video2Highlight.convert_second_to_timestamp(start_sec),
            end_time=Video2Highlight.convert_second_to_timestamp(end_sec),
            input_file=str(input_filepath),
            filter_string=filter_string,
            output_file=str(output_filepath)
        )
        command = command_str.split()
        # print(command)
        subprocess.run(command)

    def get_preview_from_video_ffmpeg(
            self,
            input_filepath:Path, 
            output_filepath:Path,
            start_sec,
            end_sec,
            resolution=(405,720),
            fps=8
        ):
        ffmpeg_command = [
            'ffmpeg',
            '-hide_banner',
            '-loglevel',
            'error',
            '-ss',
            '{start_time}',
            '-to',
            '{end_time}',
            '-i',
            '{input_file}',
            # '-c:v',
            # f"{self.config['highlight']['videoCodec']}",
            '-vf',
            '{filter_string}',
            # '-c:a',
            # f"copy",
            '-r',
            f'{fps}',
            '-an',
            '{output_file}'
        ]
        filter_string = f'scale={resolution[0]}:{resolution[1]},pad=ceil(iw/2)*2:ceil(ih/2)*2'
        # filter_string += f'scale={resolution[0]}:{resolution[1]},fps={fps}'
        command_str = ' '.join(ffmpeg_command)
        command_str = command_str.format(
            start_time=Video2Highlight.convert_second_to_timestamp(start_sec),
            end_time=Video2Highlight.convert_second_to_timestamp(end_sec),
            input_file=str(input_filepath),
            filter_string=filter_string,
            output_file=str(output_filepath)
        )
        command = command_str.split()
        # print(command)
        subprocess.run(command)

    def get_final_highlight_timestamps(self, audio_event_timestamps, scene_timestamps, energy, min_duration=20, max_duration=40):
        # logic to get final time stamps for highlight detection
        final_time_stamps = []
        # flags = [False] * len(scene_timestamps)
        latest_timestamp = 0
        # for every event start time
        scene_idx = 0
        energy_idx = 0
        curr_energy = 0
        for time_idx, start_time in enumerate(audio_event_timestamps):
            # exit condition
            if start_time <= latest_timestamp:
                continue
            # check the scene that has this start time. this will be the new start time
            final_start_time = None
            final_end_time = None
            while (scene_idx < len(scene_timestamps) - 1) and not (scene_timestamps[scene_idx][0] <= start_time <= scene_timestamps[scene_idx][1]):
                scene_idx += 1
            # print(start_time, scene_timestamps[scene_idx][0], scene_timestamps[scene_idx][1])
            final_start_time = scene_timestamps[scene_idx][0]
            final_end_time = scene_timestamps[scene_idx][1]
            curr_energy = energy[energy_idx]
            # check the end of the scene time. if less than set num of seconds, pick next scene as well
            event_duration = final_end_time - final_start_time
            while event_duration < min_duration and scene_idx < len(scene_timestamps) - 1 and energy_idx < len(energy) - 1:
                scene_idx += 1
                energy_idx += 1
                # print(len(scene_timestamps), scene_idx)
                final_end_time = scene_timestamps[scene_idx][1]
                curr_energy += energy[energy_idx]
                event_duration = final_end_time - final_start_time
            if event_duration > max_duration:
                split = (final_start_time + final_end_time) // 2
                final_time_stamps.append((final_start_time, split, curr_energy))
                final_time_stamps.append((split + 1, final_end_time, curr_energy))
            elif event_duration > 10:
                final_time_stamps.append((final_start_time, final_end_time, curr_energy))
            latest_timestamp = final_end_time
            scene_idx = 0
            curr_energy = 0
        return sorted(list(set(final_time_stamps)), key=lambda x: x[0])

    @staticmethod
    def timestamps_to_unix(timestamps, unix_start_time:int):
        unix_start_time = datetime.fromtimestamp(unix_start_time)
        final_timestamps = []
        for start, end, rmse in timestamps:
            unix_start = unix_start_time + timedelta(start)
            unix_end = unix_start_time + timedelta(end)
            final_timestamps.append((int(unix_start.timestamp()), int(unix_end.timestamp()), rmse))
        return final_timestamps
    
    @staticmethod
    def convert_to_unix(datetime_str:str):
        # Convert the datetime string to a datetime object
        dt = datetime.strptime(datetime_str, "%Y-%m-%d_%H-%M-%S")
        # Convert the datetime object to a Unix timestamp
        unix_timestamp = int(dt.timestamp())
        return unix_timestamp
    
    @staticmethod
    def mp4_to_gif(file_path, save_path=None, resolution=(512,512), remove=True, fps=8, optimize=True):
        assert file_path.suffix == '.mp4', ValueError('Incorrect file extension provided')
        if not save_path:
            gif_path = file_path.with_suffix('.gif')
        else:
            gif_path = save_path
        clip = VideoFileClip(str(file_path), target_resolution=resolution)
        clip.subclip(0,4).write_gif(str(gif_path), fps=fps, logger=None)
        clip.close()
        if remove:
            file_path.unlink()
        return gif_path
    
    @staticmethod
    def get_size(file_path, unit='bytes'):
        """
        Calculates the size of a file in given unit
        @param file_path: path to the file
        @param unit: unit of size to return
        @returns: size in given unit
        """
        file_size = file_path.stat().st_size
        exponents_map = {'bytes': 0, 'kb': 1, 'mb': 2, 'gb': 3}
        if unit not in exponents_map:
            raise ValueError("Must select from \
            ['bytes', 'kb', 'mb', 'gb']")
        else:
            size = file_size / 1024 ** exponents_map[unit]
            return round(size, 2)
        
    @staticmethod
    def gif_to_webp(file_path, save_path=None, optimize=True, remove=True):
        assert file_path.suffix == '.gif', ValueError('Incorrect file extension provided')
        if not save_path:
            webp_path = file_path.with_suffix('.webp')
        else:
            webp_path = save_path
        max_quality = 80
        min_quality = 20
        max_size_kb = 500
        if optimize:
            for quality in range(max_quality, min_quality - 20, -20):
                Image.open(str(file_path)).save(str(webp_path), save_all=True)#, quality=quality)
                size = Video2Highlight.get_size(webp_path, unit='kb')
                if size <= max_size_kb or quality == min_quality:
                    break
                else:
                    # if self.verbose:
                    #     logging.info(f'Reducing quality from {quality}')
                    webp_path.unlink()
        if remove:
            file_path.unlink()
        return webp_path

    @staticmethod
    def get_metadata_from_csv(path:Path):
        data = {
            'clip_path': [],
            'preview_path': [],
            'start_time': [],
            'end_time': [],
            'event': []
        }
        if path.exists():
            data = pd.read_csv(path).to_dict(orient='list')
        return data
    
    @staticmethod
    def get_framewise_timestamp(file_path:Path):
        import json
        command = [
            'ffprobe',
            f'{str(file_path)}',
            '-hide_banner',
            '-loglevel',
            'error',
            '-show_entries',
            'frame=coded_picture_number,best_effort_timestamp_time',
            '-of',
            'json'
        ]
        out = subprocess.check_output(command).decode('utf-8')
        # print(type(out), type(out.decode('utf-8')))
        out_dict = json.loads(out)
        with open('ffprobe.json', 'w') as f:
            json.dump(out_dict, f, indent=1)

    def is_highlight_frame(self, frame, crop_x=None, crop_y=None, return_text=False):
        events = ['wicket', 'four', 'six']
        height, width = frame.shape[:2]
        if crop_x or crop_y:
            # new_x = crop_x * width
            x_start=int(0.2*width)

            x_end=int(0.8*width)
            new_y = int(crop_y * height)
            frame = frame[new_y:int(height), x_start:x_end, :]
            cv2.imwrite('cropped-frame.png', frame)
            # aa
        res = self.reader.readtext(frame, detail=0)
        flag = False
        # for event in events:
        #     for text in res:
        #         if event in text:
        #             flag = True
        event = None
        for text in res:
            # print(text.lower().replace(' ','').replace('0','o').replace('|','i'))
            if text.lower().replace(' ','').replace('0','o').replace('|','i').replace('1','i').replace('5','s') in events:
                flag = True
                event = text.lower().replace(' ','').replace('0','o').replace('|','i').replace('1','i').replace('5','s')
                break
        # print(res,'-----',event,'------------------------------------------------------------------')
        if return_text:
            return flag, event
        return flag
    
    def seconds_to_unix(self, timestamp: tuple, init_start:int):
        start = int(init_start + (self.video_counter * timestamp[0]))
        end = int(init_start + (self.video_counter * timestamp[1]))
        return (start, end)

    def get_ocr_event_timestamps(self, video_path:Path):
        vid = cv2.VideoCapture(str(video_path))
        fps = int(vid.get(cv2.CAP_PROP_FPS))
        num_frames = int(vid.get(cv2.CAP_PROP_FRAME_COUNT))
        # print(num_frames, fps)
        frame_idx = 0
        frameskip = 7
        # pbar = tqdm.tqdm()
        start = time.time()
        # data = {}
        timestamps = list()
        while frame_idx < num_frames:
            flag, frame = vid.read()
            if frame_idx % frameskip == 0:
                if not flag:
                    break
                highlight_flag, event = self.is_highlight_frame(frame, crop_y=0.6, return_text=True)
                frame_timestamp = round(frame_idx/fps, 2)
                # print('frame timestamp:',frame_timestamp)
                # data[frame_timestamp] = text
                if highlight_flag:
                    timestamps.append([frame_timestamp, event])
            frame_idx += 1
            # pbar.update()
        end = time.time()
        print(end-start)
        # with open('ffprobe.json', 'w') as f:
        #     json.dump(data, f, indent=1)
        return timestamps

    def create_highlights_from_video(
            self, 
            video_path: Path,
            write_metadata=False,
    ):
        match_key = self.config['matchKey']
        # print('its working')

        recording_start_unix = int(video_path.stem.replace('-rewrite', ''))
        video_dir:Path = self.root_dir / match_key / 'clips'
        video_dir.mkdir(exist_ok=True, parents=True)
        preview_dir:Path = self.root_dir / match_key / 'preview'
        preview_dir.mkdir(exist_ok=True, parents=True)
        # print("it is nfsffff")
        
        if write_metadata:
            metadata_path = video_dir / 'metadata.csv'
            data = Video2Highlight.get_metadata_from_csv(metadata_path)
        self.video_counter = 1
        timestamps = self.get_ocr_event_timestamps(video_path)
        if len(timestamps) > 0:
            final_timestamps = [timestamps[0]]
            # print('final timestamps:',final_timestamps)
            # print('video counter',self.video_counter)
            for i in range(1, len(timestamps)):
                if timestamps[i][0] - timestamps[i-1][0] >= 40:
                    # final_timestamps.append(timestamps[i-1])
                    final_timestamps.append(timestamps[i])
        else:
            return []
        print(final_timestamps)
        video_timestamps = []
        for timestamp, event in final_timestamps:
            start_time, end_time = timestamp-20, timestamp+3
            if start_time < 0:
                start_time = 0
            if end_time > 120:
                end_time = 120
            if end_time - start_time <= 10:
                continue
            for (start, end), event in video_timestamps:
                if start <= start_time <= end:
                    break
            video_timestamps.append([(start_time, end_time), event])
        # print(video_timestamps)
        logger.info(f'Found {len(video_timestamps)} OCR events')
        unix_timestamps = [[self.seconds_to_unix(t, recording_start_unix), event] for t, event in video_timestamps]
        paths = []
        # return video_timestamps, unix_timestamps
        for i in range(len(unix_timestamps)):
            start_sec, end_sec = video_timestamps[i][0]
            start_unix, end_unix = unix_timestamps[i][0]
            event = unix_timestamps[i][1]
            filename=f"{start_unix}-{end_unix}.mp4"
            filepath = video_dir / filename
            if os.path.exists(filepath):
                os.remove(filepath)
            # webp_filename = filename.replace('.mp4', '.webp')
            # gif_filename = filename.replace('.mp4', '.gif')
            preview_filepath = preview_dir / filename
            # gif_filepath = preview_dir / gif_filename
            # preview_filepath = preview_dir / filename
            if os.path.exists(preview_filepath):
                os.remove(preview_filepath)
            # highlight_clip.write_videofile(str(filepath))
            self.process_video_ffmpeg(
                input_filepath=video_path,
                output_filepath=filepath,
                start_sec=start_sec,
                end_sec=end_sec,
                center_crop=True
            )
            logger.info(f'Generated highlight {filepath.name}')
            preview_resolution = (self.preview_height, self.preview_width)
            # gif_filepath = Video2Highlight.mp4_to_gif(filepath, save_path=gif_filepath, resolution=preview_resolution, remove=False)
            # preview_filepath = Video2Highlight.gif_to_webp(gif_filepath, save_path=preview_filepath, remove=True)
            self.get_preview_from_video_ffmpeg(
                input_filepath=filepath,
                output_filepath=preview_filepath,
                start_sec=3,
                end_sec=8,
                resolution=preview_resolution
            )
            logger.info(f'Generated highlight preview {preview_filepath.name}')
            paths.append((filepath, preview_filepath, event))
            if write_metadata:
                data['clip_path'].append(str(filepath))
                data['preview_path'].append(str(preview_filepath))
                data['start_time'].append(start_unix)
                data['end_time'].append(end_unix)
                data['event'].append(event)
                # print(data)
        if write_metadata:
            metadata_df = pd.DataFrame(data)
            metadata_df.to_csv(metadata_path, index=False)
        return paths


            
            




if __name__ == '__main__':
    import yaml
    with open(r'config.yaml') as f:
        config = yaml.safe_load(f)
    # clips_dir = Path('data\\a-rz--cricket--tg1743902326068002866\\highlights')
    clips_dir = Path(r"data")
    obj = Video2Highlight(clips_dir, config)
    recording_paths = [
        # Path("data\\a-rz--cricket--tg1743902326068002866\\recordings\\1718029923.mp4"),
        # Path("data\\a-rz--cricket--tg1743902326068002866\\recordings\\1718030221.mp4"),
        Path(r"data/a-rz--cricket--fe1891159962298785827/recordings/1744034706.mkv")
    ]
    for recording_path in recording_paths:
        print (recording_path)
        paths, event = obj.create_highlights_from_video(recording_path)
        print(paths, event)

