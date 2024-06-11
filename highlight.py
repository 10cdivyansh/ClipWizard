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
import math
import sys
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
            'rmse': [],
            'start_time': [],
            'end_time': []
        }
        if path.exists():
            data = pd.read_csv(path).to_dict(orient='list')
        return data

    def create_highlights_from_video(
            self, 
            video_path: Path,
            annotate_original=False,
            write_metadata=False,
        ):
        if annotate_original:
            raise NotImplementedError
        # recording_start_unix = Video2Highlight.convert_to_unix(video_path.stem)
        match_key = self.config['matchKey']
        recording_start_unix = int(video_path.stem)
        video_dir:Path = self.root_dir / match_key / 'clips'
        video_dir.mkdir(exist_ok=True, parents=True)
        preview_dir:Path = self.root_dir / match_key / 'preview'
        preview_dir.mkdir(exist_ok=True, parents=True)
        if write_metadata:
            metadata_path = video_dir / 'metadata.csv'
            data = Video2Highlight.get_metadata_from_csv(metadata_path)

        # clip = VideoFileClip(str(video_path))
        audio_filepath = self.audio_dir / video_path.with_suffix('.wav').name
        # logger.info(str(audio_filepath))
        # audio, sr = self.get_audio_from_video(clip, str(audio_filepath))
        # clip.close()
        audio, sr = self.get_audio_from_video_ffmpeg(str(video_path), str(audio_filepath))
        filtered_audio = self.filter_audio(audio, sr)
        logger.info(f'Saved audio {audio_filepath.name}')
        # filtered_audio = self.get_background_noise(filtered_audio, sr)
        scene_timestamps = [
            (math.floor(start), math.floor(end)) 
            for start,end in self.get_scene_timestamps(str(video_path)) 
            if math.floor(start)!=math.floor(end)
        ]
        # print(scene_timestamps)
        logger.info(f'Detected {len(scene_timestamps)} scenes')
        timestamps, energy = self.detect_audio_event(
            filtered_audio, sr, 
            lower_threshold_multiplier=self.config['highlight']['thresholdMultiplier']
        )
        event_timestamps = sorted(list(set(map(math.floor, timestamps))))
        logger.info(f'Detected {len(event_timestamps)} audio events')
        final_timestamps = self.get_final_highlight_timestamps(event_timestamps, scene_timestamps, energy, min_duration=15)
        unix_final_timestamps = Video2Highlight.timestamps_to_unix(final_timestamps, recording_start_unix)
        # print(final_timestamps, unix_final_timestamps)
        logger.info(f'Number of highlights found: {len(unix_final_timestamps)}')
        paths = []
        offset = self.config['highlight']['offset']
        for (start, end, rmse), (unix_start, unix_end, _) in zip(final_timestamps, unix_final_timestamps):
            # print(start, end)
            # continue
            filename=f"{recording_start_unix+start-offset}-{recording_start_unix+end+offset}.mp4"
            filepath = video_dir / filename
            if os.path.exists(filepath):
                os.remove(filepath)
            webp_filename = filename.replace('.mp4', '.webp')
            gif_filename = filename.replace('.mp4', '.gif')
            preview_filepath = preview_dir / filename
            # gif_filepath = preview_dir / gif_filename
            # preview_filepath = preview_dir / filename
            if os.path.exists(preview_filepath):
                os.remove(preview_filepath)
            # highlight_clip.write_videofile(str(filepath))
            self.process_video_ffmpeg(
                input_filepath=video_path,
                output_filepath=filepath,
                start_sec=start-3,
                end_sec=end+3,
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
            paths.append((filepath, preview_filepath))
            if write_metadata:
                data['clip_path'].append(str(filepath))
                data['preview_path'].append(str(preview_filepath))
                data['rmse'].append(rmse)
                data['start_time'].append(unix_start)
                data['end_time'].append(unix_end)
                # print(data)
        if write_metadata:
            metadata_df = pd.DataFrame(data)
            metadata_df.to_csv(metadata_path, index=False)
        return paths


if __name__ == '__main__':
    # processed_files = []
    # input_dir = 'path/to/dir'
    import yaml
    with open('config-test.yaml') as f:
        config = yaml.safe_load(f)
    print(config)
    path = Path('data\\a-rz--cricket--CX1761250034177011757\\recordings\\1711980760.mp4')

    highlight_obj = Video2Highlight(config=config)
    paths = highlight_obj.create_highlights_from_video(
        video_path=path,
        match_key='a-rz--cricket--CX1761250034177011757-test',
        write_metadata=True
    )
    print(paths)
