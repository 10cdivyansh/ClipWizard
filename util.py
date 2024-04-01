from moviepy.editor import VideoFileClip, concatenate_videoclips
from PIL import Image, ImageSequence
from datetime import datetime
from pathlib import Path
import subprocess
import pytz


PRIORITY_EVENTS = {
    'football': [
        'goal',
        'card',
        'foul',
        'penalty'
    ],
    'cricket': [
        'wicket',
        'six',
        'four'
    ]
}



def convert_unix_to_ist(unix_timestamp):
    # Convert the timestamp to datetime
    dt = datetime.fromtimestamp(unix_timestamp)
    # Create a timezone object for IST
    ist = pytz.timezone('Asia/Kolkata')
    # Localize the datetime to IST
    ist_dt = dt.replace(tzinfo=pytz.utc).astimezone(ist)
    return ist_dt

def isPriority_cricket(timeline):
    # sixer
    if 'six' in PRIORITY_EVENTS['cricket']:
        if timeline['batsman']['is_six']:
            return True
    # four
    if 'four' in PRIORITY_EVENTS['cricket']:
        if timeline['batsman']['is_four']:
            return True
    # wicket
    if 'wicket' in PRIORITY_EVENTS['cricket']:
        if timeline['bowler']['is_wicket']:
            return True
    return False

def get_confirmed_highlights(dir_path:Path, timeline:dict, sport:str):
    assert sport in PRIORITY_EVENTS.keys(), f'Invalid sport provided: {sport}.'
    # confirmed = []
    if sport == 'football':
        key_to_use = 'created'
        if key_to_use not in timeline['data']:
            key_to_use = 'at'
        if key_to_use not in timeline['data']:
            key_to_use = 'updated'
        if not timeline['event'] in PRIORITY_EVENTS[sport]:
            return None
        # try:
        event_unix = int(timeline['data'][key_to_use])
    elif sport == 'cricket':
        key_to_use = 'updated_time'
        if not key_to_use in timeline or not timeline[key_to_use]:
            key_to_use = 'entry_time'
        if not isPriority_cricket(timeline):
            return None
        event_unix = int(timeline[key_to_use])
    # except KeyError:

        # event_unix = int(timeline['data']['at'])
    for path, static_path in zip(dir_path.rglob('*.mp4'), dir_path.rglob('*.webp')):
        name = path.stem
        start_unix, end_unix = name.split('-')
        start_unix = int(start_unix)
        end_unix = int(end_unix)
        if start_unix <= event_unix <= end_unix:
            # confirmed.append(path)
            return path, static_path
    # return confirmed
        
def is_confirmed_highlight(clip_path:Path, timeline:dict, sport:str, offset=5):
    assert sport in PRIORITY_EVENTS.keys(), f'Invalid sport provided: {sport}.'
    # confirmed = []
    if sport == 'football':
        key_to_use = 'created'
        if key_to_use not in timeline['data']:
            key_to_use = 'at'
        if key_to_use not in timeline['data']:
            key_to_use = 'updated'
        if not timeline['event'] in PRIORITY_EVENTS[sport]:
            return None
        # try:
        event_unix = int(timeline['data'][key_to_use])
    elif sport == 'cricket':
        key_to_use = 'updated_time'
        if not key_to_use in timeline or not timeline[key_to_use]:
            key_to_use = 'entry_time'
        if not isPriority_cricket(timeline):
            return None
        event_unix = int(timeline[key_to_use])
    name = clip_path.stem
    start_unix, end_unix = name.split('-')
    start_unix = int(start_unix) - offset
    end_unix = int(end_unix) + offset
    if start_unix <= event_unix < end_unix:
        return True
    return False

def create_preview_with_branding(preview_path:Path, brand_id, save_path, quality=15):
    brand_folder = Path('assets') / 'campaigns' / f'id_{brand_id}'
    assert brand_folder.exists(), 'Invalid brand id provided: '+brand_id
    brand_preview = brand_folder / 'branding.webp'
    preview_img = Image.open(preview_path)
    brand_preview_path = Image.open(brand_preview)
    frames1 = [frame.copy() for frame in ImageSequence.Iterator(preview_img)]
    frames2 = [frame.copy().resize((405, 720)) for frame in ImageSequence.Iterator(brand_preview_path)]
    # Concatenate the frames
    print(len(frames1), len(frames2))
    frames = frames1 + frames2
    # Save the frames as a new gif file
    frames[0].save(save_path, save_all=True, append_images=frames[1:], loop=0, quality=quality)

def create_clip_with_branding(clip_path:Path, brand_id, save_path):
    ffmpeg_command = [
        'ffmpeg',
        '-i',
        'input_file',
        '-c:v',
        'mpeg4',
        'output_file'
    ]
    brand_folder = Path('assets') / 'campaigns' / f'id_{brand_id}'
    assert brand_folder.exists(), 'Invalid brand id provided: '+brand_id
    brand_path = brand_folder / 'branding.mp4'
    clip = VideoFileClip(str(clip_path))
    brand = VideoFileClip(str(brand_path), target_resolution=(1624, 1082))
    combined = concatenate_videoclips([clip, brand])
    combined.write_videofile(str(save_path))
    # encoding issue resolution using ffmpeg
    temp_filename = save_path.name.replace('.mp4', '-temp.mp4')
    temp_path = save_path.with_name(temp_filename)
    ffmpeg_command[2] = str(save_path)
    ffmpeg_command[-1] = str(temp_path)
    subprocess.run(ffmpeg_command)
    save_path.unlink()
    save_path = temp_path.rename(str(save_path))




if __name__ == '__main__':
    preview_path = Path('data\\1675452824412098573\highlights\\1675452824412098573\clips\\1710056678-1712043878.mp4')
    brand_id = 1
    save_path = Path('data\\220900\highlights\\220900\\branding\clips\id_1\\1710056678-1712043878.mp4')
    create_clip_with_branding(preview_path, brand_id, save_path)