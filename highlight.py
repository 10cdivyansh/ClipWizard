from moviepy.editor import VideoFileClip, ColorClip, CompositeVideoClip
from scenedetect import detect, ContentDetector
from scipy.signal import butter, lfilter
from datetime import datetime, timedelta
from moviepy.video.fx.all import crop
from pathlib import Path
import noisereduce as nr
from PIL import Image
import pandas as pd
import numpy as np
import subprocess
import logging
import librosa
import time
import math
import cv2
import sys
import os

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger(__name__)


class Video2Highlight:
    def __init__(self, root_dir='./data'):
        self.root_dir = Path(root_dir) if not isinstance(root_dir, Path) else root_dir
        self.width = 1082
        self.height = 1624
        self.recording_width = 1280
        self.recording_height = 720
        self.audio_dir = self.root_dir / 'audio'
        self.audio_dir.mkdir(exist_ok=True, parents=True)
        self.ffmpeg_command = [
            'ffmpeg',
            '-ss',
            '{start_time}',
            '-to',
            '{end_time}',
            '-i',
            '{input_file}',
            '-c:v',
            'mpeg4',
            '-vf',
            '{filter_string}',
            '-c:a',
            'aac',
            '{output_file}'
        ]

    def get_audio_from_video(self, clip: VideoFileClip, audio_filepath: str):
        # clip = VideoFileClip(video_path)
        if not os.path.exists(audio_filepath):
            clip.audio.write_audiofile(audio_filepath)
        # clip.close()
        y, sr = librosa.load(audio_filepath)
        return y, sr
    
    def remove_silent_parts(self, audio, sr, video:VideoFileClip, threshold=0.01):
        frame_length = sr * 1  # 1 second
        num_frames = int(np.ceil(len(audio) / frame_length))
        # Pad the signal with zeros to ensure all frames have equal length
        y_padded = np.pad(audio, (0, num_frames * frame_length - len(audio)), 'constant')
        # Split the padded signal into frames
        frames = np.array([y_padded[i:i + frame_length] for i in range(0, len(y_padded), frame_length)])
        # Identify silent parts in each segment
        silent_parts = [(i, i+1) for i, frame in enumerate(frames) if np.mean(np.abs(frame)) < threshold]
        # Convert segment indices to time
        silent_times = [(start/sr, end/sr) for start, end in silent_parts]
        final_clips = []
        final_segments = []
        if len(silent_times) == 0:
            return video, audio
        prev_start = 0
        for start, end in silent_times:
            if start!= 0:
                trimmed_segment = audio[librosa.time_to_samples((prev_start, start), sr=sr)]
                final_segments.append(trimmed_segment)
                final_clips.append(video.subclip(prev_start, start))
            prev_start = end
        final_video = CompositeVideoClip(final_clips)
        final_audio = np.concatenate(final_segments)
        return final_video, final_audio

    # def remove_silent_parts(self, video:VideoFileClip, threshold=0.01):
    #     # Get the audio of the video as an array
    #     # audio_array = video.audio.to_soundarray()

    #     # Extract the audio as a list of samples
    #     audio_samples = list(video.audio.iter_frames())

    #     # Convert the list of samples to a NumPy array
    #     audio_array = np.array(audio_samples)

    #     # Calculate the volume of the audio
    #     volume = np.sqrt(np.mean(audio_array**2, axis=-1))
    #     # Find the parts of the video where the volume is above the threshold
    #     final_video = None
    #     start = 0.0
    #     for i in tqdm.trange(1, len(volume)):
    #         if volume[i] > threshold and volume[i-1] <= threshold:
    #             start = i / video.audio.fps
    #         elif volume[i] <= threshold and volume[i-1] > threshold:
    #             end = i / video.audio.fps
    #             # clips.append(video.subclip(start, end))
    #             if final_video:
    #                 final_video = CompositeVideoClip([final_video, video.subclip(start, end)])
    #             else:
    #                 final_video = video.subclip(start, end)
    #     # Concatenate the clips with sound
    #     # final_video = CompositeVideoClip(clips)
    #     return final_video
    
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
    def center_crop(clip: VideoFileClip, width, height):
        (w, h) = clip.size
        crop_width = int(h * (9/16))
        x1 = (w - crop_width) // 2
        x2 = x1 + crop_width
        y1, y2 = 0, h
        cropped_clip = crop(clip, x1=x1, y1=y1, x2=x2, y2=y2)
        cropped_clip = cropped_clip.resize((width, height))
        return cropped_clip
    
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
        filter_string += f'scale={self.width}:{self.height}'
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
        print(command)
        subprocess.run(command)
    
    def annotate_on_video(self, clip:VideoFileClip, timestamps):
        (w, h) = clip.size
        crop_width = int(h * (9/16))
        left = (w - crop_width) // 2
        right = left + crop_width
        top, bottom = 0, h
        rectangles = []
        for start_time, end_time in timestamps:
            rectangle = ColorClip((right-left, bottom-top), col=np.array([255, 255, 255], dtype='uint8'))
            # rectangle = ColorClip((right-left, bottom-top), col=0.2, ismask=True)
            # Set the rectangle's start time, duration, and position
            duration = end_time - start_time
            rectangle = rectangle.set_start(start_time).set_duration(duration).set_position('center')
            rectangles.append(rectangle)
        # Overlay the rectangle on the video
        final_video = CompositeVideoClip([clip]+rectangles)
        # clip.f
        # final_video.write_videofile('screen-recordings\\video-annotated.mp4')
        return final_video

    def get_final_highlight_timestamps(self, audio_event_timestamps, scene_timestamps, energy, min_duration=20):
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
            if event_duration > 40:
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
            'webp_path': [],
            'static_path': [],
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
            match_key: int = None,
            # match_start_unix:int,
            annotate_original=False,
            write_metadata=False,
        ):
        if annotate_original:
            raise NotImplementedError
        # recording_start_unix = Video2Highlight.convert_to_unix(video_path.stem)
        match_key = str(match_key)
        recording_start_unix = int(video_path.stem)
        video_dir:Path = self.root_dir / match_key / 'clips'
        video_dir.mkdir(exist_ok=True, parents=True)
        preview_dir:Path = self.root_dir / match_key / 'preview'
        preview_dir.mkdir(exist_ok=True, parents=True)
        static_dir:Path = self.root_dir / match_key / 'static'
        static_dir.mkdir(exist_ok=True, parents=True)
        if write_metadata:
            metadata_path = video_dir / 'metadata.csv'
            data = Video2Highlight.get_metadata_from_csv(metadata_path)

        clip = VideoFileClip(str(video_path))
        audio_filepath = self.audio_dir / video_path.with_suffix('.wav').name
        audio, sr = self.get_audio_from_video(clip, str(audio_filepath))
        # clip, audio = self.remove_silent_parts(audio, sr, clip)
        clip.close()
        filtered_audio = self.filter_audio(audio, sr)
        # filtered_audio = self.get_background_noise(filtered_audio, sr)
        scene_timestamps = [
            (math.floor(start), math.floor(end)) 
            for start,end in self.get_scene_timestamps(str(video_path)) 
            if math.floor(start)!=math.floor(end)
        ]
        print(scene_timestamps)
        timestamps, energy = self.detect_audio_event(filtered_audio, sr, lower_threshold_multiplier=100)
        event_timestamps = sorted(list(set(map(math.floor, timestamps))))
        print(event_timestamps)
        final_timestamps = self.get_final_highlight_timestamps(event_timestamps, scene_timestamps, energy, min_duration=15)
        unix_final_timestamps = Video2Highlight.timestamps_to_unix(final_timestamps, recording_start_unix)
        print(final_timestamps, unix_final_timestamps)
        paths = []
        # offset = 2
        for (start, end, rmse), (unix_start, unix_end, _) in zip(final_timestamps, unix_final_timestamps):
            # print(start, end)
            # continue
            # highlight_clip: VideoFileClip = clip.subclip(start, end)
            # highlight_clip = Video2Highlight.center_crop(
            #     highlight_clip, self.width, self.height
            # )
            filename=f"{recording_start_unix+start}-{recording_start_unix+end}.mp4"
            filepath = video_dir / filename
            if os.path.exists(filepath):
                os.remove(filepath)
            webp_filename = filename.replace('.mp4', '.webp')
            gif_filename = filename.replace('.mp4', '.gif')
            webp_filepath = preview_dir / webp_filename
            gif_filepath = preview_dir / gif_filename
            if os.path.exists(webp_filepath):
                os.remove(webp_filepath)
            static_filename = filename.replace('.mp4', '.png')
            static_filepath = static_dir / static_filename
            if os.path.exists(static_filepath):
                os.remove(static_filepath)
            # highlight_clip.write_videofile(str(filepath))
            self.process_video_ffmpeg(
                input_filepath=video_path,
                output_filepath=filepath,
                start_sec=start,
                end_sec=end,
                center_crop=True
            )
            # # encoding issue resolution using ffmpeg
            # temp_filename = filepath.name.replace('.mp4', '-temp.mp4')
            # temp_path = filepath.with_name(temp_filename)
            # self.ffmpeg_command[2] = str(filepath)
            # self.ffmpeg_command[-1] = str(temp_path)
            # subprocess.run(self.ffmpeg_command)
            # filepath.unlink()
            # filepath = temp_path.rename(str(filepath))
            gif_filepath = Video2Highlight.mp4_to_gif(filepath, save_path=gif_filepath, resolution=(720, 405), remove=False)
            webp_filepath = Video2Highlight.gif_to_webp(gif_filepath, save_path=webp_filepath, remove=True)
            # highlight_clip.subclip(0, 4).write_videofile(str(webp_filepath), codec='libwebp')
            frame = VideoFileClip(str(filepath)).get_frame(0.5)
            static_img = cv2.cvtColor(cv2.resize(frame, (405, 720)), cv2.COLOR_BGR2RGB)
            cv2.imwrite(str(static_filepath), static_img)
            paths.append((filepath, webp_filepath))
            if write_metadata:
                data['clip_path'].append(str(filepath))
                data['webp_path'].append(str(webp_filepath))
                data['static_path'].append(str(static_filepath))
                data['rmse'].append(rmse)
                data['start_time'].append(unix_start)
                data['end_time'].append(unix_end)
                # print(data)
        if write_metadata:
            metadata_df = pd.DataFrame(data)
            metadata_df.to_csv(metadata_path, index=False)
        return paths

def get_latest_file(dirpath:Path):
    global queue
    global processed_files
    files = dirpath.rglob('*.mp4')
    sorted_by_oldest_file_created = sorted(files, key=lambda x: x.stat().st_ctime)
    for oldest_file_created in sorted_by_oldest_file_created:
        if oldest_file_created not in set(processed_files):
            queue.append(oldest_file_created)
            processed_files.append(oldest_file_created)
            return

def process_files(obj:Video2Highlight, dirpath:Path, waitfor):
    global queue
    while True:
        get_latest_file(dirpath)
        while len(queue) == 0:
            # print('waiting...')
            continue
        filepath:Path = queue.pop(0)
        print(filepath)
        while True:
            try:
                size1 = filepath.stat().st_size
                time.sleep(waitfor)  # wait for specified second
                size2 = filepath.stat().st_size
                print(size1, type(size1), size2, type(size2), size2 - size1)
                if size1 == size2:  # if the file size hasn't changed, break the loop
                    break
            except OSError:
                pass  # if the file is not accessible, skip it
        obj.create_highlights_from_video(Path(filepath), write_metadata=True)



if __name__ == '__main__':
    # processed_files = []
    # input_dir = 'path/to/dir'
    path = Path('data\\a-rz--cricket--CX1761250034177011757\\recordings\\1711982360.mp4')

    highlight_obj = Video2Highlight()
    paths = highlight_obj.create_highlights_from_video(
        video_path=path,
        match_key='a-rz--cricket--CX1761250034177011757-test',
        write_metadata=True
    )
    print(paths)
