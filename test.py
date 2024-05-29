from moviepy.editor import VideoFileClip
from pathlib import Path
from PIL import Image
import subprocess
import imageio
import tqdm
import glob
import cv2
import os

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

def get_webp(mp4_path, webp_path, png_path):
    cap1 = cv2.VideoCapture(str(mp4_path))
    height = 720 # extra one during preview encoding
    width = 405
    frames = []
    i = 0
    start_time, end_time = 5, 10
    fps = 8
    start_frame = int(start_time * fps)
    end_frame = int(end_time * fps)
    cap1.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
    # while cap1.isOpened():
    for _ in range(start_frame, end_frame):
        flag, frame = cap1.read()
        if not flag:
            break
        frame = cv2.resize(frame, (width, height))
        _, buf = cv2.imencode(".webp", frame, [cv2.IMWRITE_WEBP_QUALITY, 15])
        img = cv2.imdecode(buf, 1)
        # print(img.shape)
        frames.append(cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA))
        if i == 0:
            cv2.imwrite(str(png_path), img)
        i += 1
    # cv2.imwrite(str(save_path.with_suffix('.png')), frames[0])
    imageio.mimsave(str(webp_path), frames, 'WEBP', duration=5)
    webp_path = compress_webp(Path(webp_path))
    # return webp_path


if __name__ == '__main__':
    mp4_dir = 'data\\trending\mp4'
    webp_dir = 'data\\trending\webp'
    png_dir = 'data\\trending\png'
    mp4_filenames = os.listdir(mp4_dir)

    for filename in tqdm.tqdm(mp4_filenames):
        mp4_path = os.path.join(mp4_dir, filename)
        webp_path = os.path.join(webp_dir, filename.replace('.mp4', '.webp'))
        png_path = os.path.join(png_dir, filename.replace('.mp4', '.png'))
        get_webp(mp4_path, webp_path, png_path)
        # break