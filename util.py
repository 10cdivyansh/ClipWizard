from moviepy.editor import VideoFileClip, concatenate_videoclips, clips_array
from moviepy.video.fx.all import crop
from PIL import Image, ImageSequence
from datetime import datetime
from pathlib import Path
import numpy as np
import subprocess
import imageio
import logging
import pytz
import time
import cv2
import sys
import re

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger(__name__)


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

def isPriority_cricket(timeline, captured_event):
    # sixer
    if 'six' in PRIORITY_EVENTS['cricket']:
        if timeline['batsman']['is_six'] and captured_event == 'six':
            return True
    # four
    if 'four' in PRIORITY_EVENTS['cricket']:
        if timeline['batsman']['is_four'] and captured_event == 'four':
            return True
    # wicket
    if 'wicket' in PRIORITY_EVENTS['cricket']:
        if timeline['bowler']['is_wicket'] and captured_event == 'wicket':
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
        
def is_confirmed_highlight(clip_path:Path, timeline:dict, sport:str, captured_event:str, offset=5):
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
        if not isPriority_cricket(timeline, captured_event):
            return None
        event_unix = int(timeline[key_to_use])
    name = clip_path.stem
    start_unix, end_unix = name.split('-')
    start_unix = int(start_unix) - offset
    end_unix = int(end_unix) + offset
    if start_unix <= event_unix < end_unix:
        return True
    return False

def overlay(base_img, overlay_img, top_left_corner=(0,0)):
    left_x, top_y = top_left_corner
    overlay_height, overlay_width = overlay_img.shape[:2]
    # Split the overlay image into BGR channels and alpha channel
    overlay_bgr = overlay_img[:, :, :3]  # Channels 0-2
    overlay_mask = cv2.merge([overlay_img[:, :, 3:], overlay_img[:, :, 3:], overlay_img[:, :, 3:]])  # Channel 3
    # Convert the images to the same data type
    base_img = base_img.astype(float)
    overlay_bgr = overlay_bgr.astype(float)
    # Normalize the alpha mask to keep intensity between 0 and 1
    overlay_mask = overlay_mask / 255.0
    # Multiply the overlay with the alpha channel
    # print(overlay_mask.shape, overlay_bgr.shape)
    overlay_bgr = cv2.multiply(overlay_mask, overlay_bgr)
    # Multiply the base (where the overlay is to be placed) with inverse of the alpha mask
    base_img[top_y:top_y+overlay_height, left_x:left_x+overlay_width] = cv2.multiply(1.0 - overlay_mask, base_img[top_y:top_y+overlay_height, left_x:left_x+overlay_width])
    # Add the base and overlay images
    out_img = cv2.add(base_img[top_y:top_y+overlay_height, left_x:left_x+overlay_width], overlay_bgr)
    # Replace the region of the base image with the output image
    base_img[top_y:top_y+overlay_height, left_x:left_x+overlay_width] = out_img
    # Convert the output image to uint8
    base_img = base_img.astype(np.uint8)
    # print(base_img.shape)
    return base_img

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

def compress_webp(path:Path, max_filesize_kb=300, min_quality=5, max_quality=80):
    temp_path = path.with_name(path.name.replace('.webp', '-temp.webp'))
    for quality in range(max_quality, min_quality, -min_quality):
        Image.open(path).save(temp_path, save_all=True, optimize=True, quality=quality)
        size_kb = get_size(temp_path, unit='kb')
        if size_kb <= max_filesize_kb:
            break
    path.unlink()
    path = temp_path.rename(path)
    return path

def add_text_overlay(img, text):
    font = cv2.FONT_HERSHEY_TRIPLEX
    scale = 4
    thickness = 10
    color = (255, 255, 255)  # white
    # Calculate the size of the text box
    text_size, _ = cv2.getTextSize(text, font, scale, thickness)
    # Calculate the coordinates of the top left corner of the text box
    text_x = (img.shape[1] - text_size[0]) // 2
    text_y = (img.shape[0] + text_size[1]) // 4
    # Add the text to the image
    cv2.putText(img, text, (text_x, text_y), font, scale, color, thickness)
    return img


def create_preview_with_branding(preview_path:Path, brand_id, save_path, text_overlay=None, quality=15):
    if brand_id:
        brand_folder = Path('assets') / 'campaigns' / f'id_{brand_id}'
        assert brand_folder.exists(), 'Invalid brand id provided: '+brand_id
        # brand_preview = brand_folder / 'branding.webp'
        brand_logo_path = brand_folder / 'branding.png'
        cap1 = cv2.VideoCapture(str(preview_path))
        width = int(cap1.get(cv2.CAP_PROP_FRAME_HEIGHT)) - 1 # extra one during preview encoding
        height = int(cap1.get(cv2.CAP_PROP_FRAME_WIDTH))
        logo_img = cv2.imread(str(brand_logo_path), cv2.IMREAD_UNCHANGED)
        logo_img = cv2.resize(
            logo_img, 
            (int(logo_img.shape[0]/1.5), int(logo_img.shape[1]/1.5))
        )
        frames = []
        while cap1.isOpened():
            flag, frame = cap1.read()
            if not flag:
                break
            frame = cv2.resize(frame, (width, height))
            frame = overlay(frame, logo_img, (10,10))
            if text_overlay:
                frame = add_text_overlay(frame, text_overlay)
            _, buf = cv2.imencode(".webp", frame, [cv2.IMWRITE_WEBP_QUALITY, quality])
            img = cv2.imdecode(buf, 1)
            # print(img.shape)
            frames.append(cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA))
        # cv2.imwrite(str(save_path.with_suffix('.png')), frames[0])
        imageio.mimsave(str(save_path), frames, 'WEBP')
        logger.info('Compressing preview...')
        save_path = compress_webp(save_path)
        size = get_size(save_path, unit='kb')
        logger.info(f'Size of {save_path.name} after compression={size} KB')
        return save_path
    else:
        cap1 = cv2.VideoCapture(str(preview_path))
        width = int(cap1.get(cv2.CAP_PROP_FRAME_HEIGHT)) - 1 # extra one during preview encoding
        height = int(cap1.get(cv2.CAP_PROP_FRAME_WIDTH))
        frames = []
        while cap1.isOpened():
            flag, frame = cap1.read()
            if not flag:
                break
            frame = cv2.resize(frame, (width, height))
            if text_overlay:
                frame = add_text_overlay(frame, text_overlay)
            _, buf = cv2.imencode(".webp", frame, [cv2.IMWRITE_WEBP_QUALITY, quality])
            img = cv2.imdecode(buf, 1)
            # print(img.shape)
            frames.append(cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA))
        # cv2.imwrite(str(save_path.with_suffix('.png')), frames[0])
        imageio.mimsave(str(save_path), frames, 'WEBP')
        logger.info('Compressing preview...')
        save_path = compress_webp(save_path)
        size = get_size(save_path, unit='kb')
        logger.info(f'Size of {save_path.name} after compression={size} KB')
        return save_path


def create_clip_with_branding(clip_path:Path, brand_id, save_path:Path):
    ffmpeg_command = [
        'ffmpeg',
        '-hide_banner',
        '-loglevel',
        'error',
        '-f',
        'concat',
        '-safe',
        '0',
        '-i',
        '{input_text_file}',
        '-c',
        'copy',
        '{output_file}'
    ]
    brand_folder = Path('assets') / 'campaigns' / f'id_{brand_id}'
    assert brand_folder.exists(), 'Invalid brand id provided: '+brand_id
    brand_path = brand_folder / 'branding.mp4'
    text_file = Path('tempfile.txt')
    with text_file.open('w', encoding='utf-8') as f:
        f.write('')
        f.writelines([
            'file '+str(clip_path.as_posix())+'\n',
            'file '+str(brand_path.as_posix())+'\n'
        ])
    command_str = ' '.join(ffmpeg_command).format(
        input_text_file=str(text_file),
        output_file=str(save_path)
    )
    command = command_str.split()
    subprocess.run(command)

def extract_text_between_tags(text, tag):
    pattern = f"<{tag}>(.*?)</{tag}>"
    matches = re.findall(pattern, text)
    try:
        event = list(set(matches))[0].upper().replace('!', '')
    except:
        event = ''
    if event == '':
        players = ''
    else:
        players = text.split(':')[0]
    # players = text.split(':')[0]
    return players, event

def get_share_text(config, comment, platform):
    sharetext = config['upload'][platform]['shareText']
    players_comment, event_comment = extract_text_between_tags(comment, 'b')
    final = f'{players_comment}, *{event_comment}!* \n\n{sharetext}'
    return final, event_comment

def center_crop(clip, width, height):
    (w, h) = clip.size
    crop_width = int(h * (9/16))
    x1 = (w - crop_width) // 2
    x2 = x1 + crop_width
    y1, y2 = 0, h
    cropped_clip = crop(clip, x1=x1, y1=y1, x2=x2, y2=y2)
    cropped_clip = cropped_clip.resize((width, height))
    return cropped_clip

def add_reaction_to_highlight(video_path1, video_path2, output_path, video2_volume=0.1, aspect_ratio='7:3'):
    # Load the video clips
    video1 = VideoFileClip(video_path1)
    video2 = VideoFileClip(video_path2)

    # Extract the audio from video1
    # audio_video1 = video1.audio

    # Resize the videos to fit the dimensions
    video1_resized = video1.resize((1082, 974))
    video2_resized = video2.resize((1082, 650))

    # Calculate the duration of each video
    duration_video1 = video1.duration
    duration_video2 = video2.duration

    num_repeats = int(duration_video1 / duration_video2) + 1

    # Repeat video2 as necessary
    repeated_video2 = concatenate_videoclips([video2_resized] * num_repeats)

    # Trim the repeated video2 to match the duration of video1
    repeated_video2 = repeated_video2.subclip(0, duration_video1)

    # Adjust the volume of repeated video2
    repeated_video2 = repeated_video2.volumex(video2_volume)
    test=clips_array([[video1_resized],[repeated_video2]])

    # # Concatenate the resized videos vertically
    # final_clip = concatenate_videoclips([video1_resized, video2_resized])

    # Write the final clip to a file
    test.write_videofile(output_path, fps=24)

if __name__ == '__main__':
    preview_path = Path('data\\a-rz--cricket--CX1761250034177011757-test\highlights\\a-rz--cricket--CX1761250034177011757-test\preview\\1712746478-1712746493.mp4')
    brand_id = 1
    save_path = Path('data\\a-rz--cricket--CX1761250034177011757-test\highlights\\a-rz--cricket--CX1761250034177011757-test\\branding\id_1\preview\\1712746478-1712746493.webp')
    create_preview_with_branding(preview_path, brand_id, save_path, quality=5, text_overlay='SIX!')