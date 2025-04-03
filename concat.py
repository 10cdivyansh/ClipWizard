from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
from PIL import Image
import numpy as np
import traceback
import textwrap
import ffmpeg
import tqdm
import webp
import cv2
import os


def overlay_frame_clip(base_img, overlay_img):
    # left_x, top_y = top_left_corner
    # overlay_height, overlay_width = overlay_img.shape[:2]
    # Split the overlay image into BGR channels and alpha channel
    overlay_bgr = overlay_img[:, :, :3]  # Channels 0-2
    overlay_mask = cv2.merge([overlay_img[:, :, 3:], overlay_img[:, :, 3:], overlay_img[:, :, 3:]])  # Channel 3
    # print(np.unique(overlay_mask))
    fill_mask = np.zeros((base_img.shape[0]-overlay_img.shape[0], 1082, 3), dtype=np.uint8)
    # print(fill_mask.shape, overlay_mask.shape)
    overlay_mask = cv2.vconcat([fill_mask, overlay_mask])
    fill_overlay = np.zeros((base_img.shape[0]-overlay_img.shape[0], 1082, 3), dtype=np.uint8)
    overlay_bgr = cv2.vconcat([fill_overlay, overlay_bgr])
    # overrlay_mask = cv2.vconcat()
    # Convert the images to the same data type
    base_img = base_img.astype(float)
    overlay_bgr = overlay_bgr.astype(float)
    # Normalize the alpha mask to keep intensity between 0 and 1
    overlay_mask = overlay_mask / 255.0
    # Multiply the overlay with the alpha channel
    # print(overlay_mask.shape, overlay_bgr.shape)
    # print(base_img.dtype, overlay_mask.dtype)
    overlay_bgr = cv2.multiply(overlay_mask, overlay_bgr)
    # overlay_mask = cv2.multiply(overlay_mask, opacity)
    # Multiply the base (where the overlay is to be placed) with inverse of the alpha mask
    # print(overlay_mask.shape, base_img.shape)
    # base_img[top_y:top_y+overlay_height, left_x:left_x+overlay_width] = cv2.multiply(1.0 - overlay_mask, base_img[top_y:top_y+overlay_height, left_x:left_x+overlay_width])
    base_img = cv2.multiply(1.0 - overlay_mask, base_img)
    # Add the base and overlay images
    # out_img = cv2.add(base_img[top_y:top_y+overlay_height, left_x:left_x+overlay_width], overlay_bgr)
    out_img = cv2.add(base_img, overlay_bgr)
    # Replace the region of the base image with the output image
    # base_img[top_y:top_y+overlay_height, left_x:left_x+overlay_width] = out_img
    base_img = out_img
    # Convert the output image to uint8
    base_img = base_img.astype(np.uint8)
    # print(base_img.shape)
    # cv2.imwrite('test.png', base_img)
    # aaa
    return base_img

def overlay_frame_preview(base_img, overlay_img, top_left_corner=(0,0)):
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
    # print(overlay_bgr.shape, overlay_mask.shape)
    overlay_bgr = cv2.multiply(overlay_mask, overlay_bgr)
    # overlay_mask = cv2.multiply(overlay_mask, opacity)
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

def resize_image(src_img, dst_img_size):
    # Get the dimensions of the source image
    src_height, src_width = src_img.shape[:2]
    # Calculate the aspect ratio of the source image
    src_aspect_ratio = src_width / src_height
    # Get the dimensions of the destination image
    dst_width, dst_height = dst_img_size
    # Calculate the aspect ratio of the destination image
    dst_aspect_ratio = dst_width / dst_height
    # Determine the new width and height of the source image
    if dst_aspect_ratio > src_aspect_ratio:
        new_width = int(dst_height * src_aspect_ratio)
        new_height = dst_height
    else:
        new_height = int(dst_width / src_aspect_ratio)
        new_width = dst_width
    # Resize the source image while maintaining its aspect ratio
    resized_img = cv2.resize(src_img, (new_width, new_height))
    return resized_img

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

def apply_overlay_to_clip(file_path, event_type, add_to='last', text=None):
    assert add_to in ['first', 'last']
    save_path = str(Path(file_path).with_name(os.path.basename(file_path).replace('.mp4', f'-{event_type}.mp4')))
    asset_path = os.path.join('assets/overlays/highlight', f'{event_type}.webp')
    water_mark = False
    if water_mark:
        asset_path = os.path.join('assets/overlays/highlight-withWatermark', f'{event_type}.webp')
    else:
        asset_path = os.path.join('assets/overlays/highlight-noWattermark', f'{event_type}.webp')
    
    # asset_path = os.path.join('assets/overlays/highlight-withWatermark', f'{event_type}.webp')
    video_frames = []
    asset_frames = []
    with open(str(asset_path), 'rb') as f:
        webp_data = webp.WebPData.from_buffer(f.read())
        dec = webp.WebPAnimDecoder.new(webp_data)
        for arr, _ in dec.frames():
            # frame = cv2.resize(arr, )
            color = cv2.cvtColor(arr, cv2.COLOR_BGRA2RGBA)
            asset_frames.append(color)
            asset_frames.append(color)
    cap = cv2.VideoCapture(str(file_path))
    frame_idx = 0
    # video_width, video_height, _ = video_frames[0].shape
    pbar = tqdm.tqdm(desc='Adding overlay to video...')
    font_path = r"assets/fonts/Roboto-Bold.ttf"
    font = ImageFont.truetype(font_path, 100)
    while(cap.isOpened()): 
        ret, frame = cap.read()
        if not ret:
            break
        # video_frames.append(frame)
        # asset_frame = resize_image(asset_frames[frame_idx], frame.shape[:-1])
        asset_frame = asset_frames[frame_idx]
        # cv2.imwrite('frame.png', asset_frame)
        # print(frame.shape, asset_frame.shape)
        # frame = overlay_frame_clip(frame, asset_frame)
        frame = overlay_frame_preview(frame, asset_frame)
        if text:
            # text = text.replace('<b>', '').replace('</b>', '').replace(':', ',')
            text = text.split(':')[0]
            player1, player2 = text.split(' to ')
            player1 = player1.split()[-1]
            player2 = player2.split()[-1]
            final_text = f'{player1} to {player2}'
            org_x, org_y = int(frame.shape[1] * (7/10)) - 225, -350
            # frame = cv2.putText(frame, text, (x, y), cv2.FONT_HERSHEY_DUPLEX, 2, color=(255, 255, 255))
            wrapped_text = textwrap.wrap(final_text, width=15)
            # print(wrapped_text)
            frame_pil = Image.fromarray(frame)
            draw_dummy = ImageDraw.Draw(frame_pil)
            for i, line in enumerate(wrapped_text):
                textsize = cv2.getTextSize(line, cv2.FONT_HERSHEY_DUPLEX, 1.75, 2)[0]
                gap = textsize[1] + 10
                y = org_x + int((frame.shape[0] + textsize[1]) / 2) + i * gap
                if i > 0:
                    y += 50
                x = org_y + int((frame.shape[1] - textsize[0]) / 2)
                # frame = cv2.putText(
                #     frame, line, (x, y), cv2.FONT_HERSHEY_DUPLEX,
                #     1.75, (255,255,255), 2, 
                #     lineType = cv2.LINE_AA
                # )
                draw_dummy.text((x, y), line, font=font, fill=(255, 255, 255))
            frame = np.array(frame_pil)
            # cv2.imwrite('frame.png', frame)
            # aa
        #     video_frames.append(frame)
        # else:
        video_frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        frame_idx = (frame_idx + 1) % len(asset_frames)
        pbar.update()
    pbar.close()
    # save video with audio
    temp_audio = 'audio.wav'
    if os.path.exists(temp_audio):
        os.remove(temp_audio)
    (
        ffmpeg
        .input(file_path)
        .output(temp_audio)
        .run(quiet=True)
    )
    audio_stream = ffmpeg.input(temp_audio)
    process = (
        ffmpeg
        .input('pipe:', format='rawvideo', pix_fmt='rgb24', s='{}x{}'.format(video_frames[0].shape[1], video_frames[0].shape[0]))
        # .concat(audio_stream)
        .output(save_path, vcodec='mpeg4')#, pix_fmt='yuv420p')
        .run_async(pipe_stdin=True, quiet=True)
    )
    for frame in video_frames:
        try:
            process.stdin.write(
                frame
                .astype(np.uint8)
                .tobytes()
            )
        except:
            traceback.print_exc()
    process.stdin.close()
    process.wait()
    new_save_path = str(Path(file_path).with_name(os.path.basename(file_path).replace('.mp4', f'-{event_type}-withaudio.mp4')))
    video_stream = ffmpeg.input(save_path)
    ffmpeg.concat(video_stream, audio_stream, v=1, a=1).output(new_save_path, vcodec='mpeg4', acodec='aac').run(quiet=True)
    return Path(new_save_path)

def apply_overlay_to_preview(file_path, event_type, add_to='last', max_size_kb=400, bottom_text=None, top_text=None):
    assert add_to in ['first', 'last']
    save_path = str(Path(file_path).with_name(os.path.basename(file_path).replace('.webp', f'-{event_type}.webp')))
    asset_path = os.path.join('assets/overlays/preview-bottom', f'{event_type}.webp')
    video_frames = []
    asset_frames = []
    with open(file_path, 'rb') as f:
        webp_data = webp.WebPData.from_buffer(f.read())
        dec = webp.WebPAnimDecoder.new(webp_data)
        for i, (arr, _) in enumerate(dec.frames()):
            # if i%2 == 0:
            video_frames.append(cv2.cvtColor(arr, cv2.COLOR_BGRA2BGR))
        if len(video_frames) > 24: # three times of fps
            video_frames = [video_frame for i, video_frame in enumerate(video_frames) if i%2 == 0]
        if len(video_frames) == 1:
            video_frames = [video_frames[0]] * 16
    with open(asset_path, 'rb') as f:
        webp_data = webp.WebPData.from_buffer(f.read())
        dec = webp.WebPAnimDecoder.new(webp_data)
        for arr, _ in dec.frames():
            # frame = cv2.resize(arr, )
            asset_frames.append(arr)
            # asset_frames.append(arr)
    # video_width, video_height, _ = video_frames[0].shape
    # print(video_width, video_height)
    if add_to == 'last':
        start_frame = len(video_frames) - len(asset_frames)
    else:
        start_frame = 0
    frame_idx = 0
    final_frames = []
    while frame_idx < len(video_frames):
        if frame_idx >= start_frame and frame_idx < len(asset_frames):
            # add overlay
            # asset_frame = cv2.resize(asset_frames[frame_idx], resize_dim)
            # asset_frame = resize_image(asset_frames[frame_idx], (video_width, video_height))
            asset_frame = cv2.resize(asset_frames[frame_idx], (405, 720))
            # print(asset_frame.shape)
            # cv2.imwrite('frame.png', asset_frame)
            frame = overlay_frame_preview(video_frames[frame_idx], asset_frame)
            final_frames.append(Image.fromarray(frame))
        else:
            final_frames.append(Image.fromarray(video_frames[frame_idx]))
        frame_idx += 1
    # add text
    if bottom_text or top_text:
        font_path = r"assets/fonts/Roboto-Bold.ttf"
        top_font = ImageFont.truetype(font_path, 40, encoding='unic')
        bottom_font = ImageFont.truetype(font_path, 40, encoding='unic')
        # flag_font_path = 'assets/fonts/NotoColorEmoji-Regular.ttf'
        # flag_font = ImageFont.truetype(flag_font_path, 40, encoding='unic')
        if top_text:
            # teamA vs teamB
            x, y = 100, 10
            transparency = .25  # Degree of transparency, 0-100%
            opacity = int(255 * transparency)
            for i in range(len(final_frames)):
                draw_dummy = ImageDraw.Draw(final_frames[i])
                draw_dummy.text((x, y), top_text, font=top_font, fill=(255, 255, 255, opacity))
                # draw_dummy.text((x, y), top_text, font=flag_font)
                # final_frames[i].save('frame.png')
        if bottom_text:
            text = bottom_text.split(':')[0]
            player1, player2 = text.split(' to ')
            player1 = player1.split()[-1]
            player2 = player2.split()[-1]
            final_text = f'{player1} to {player2}'
            for i in range(len(final_frames)):
                org_x, org_y = int(final_frames[i].size[1] * (7/10)) - 280, -170
                wrapped_text = textwrap.wrap(final_text, width=10)
                # print(wrapped_text)
                draw_dummy = ImageDraw.Draw(final_frames[i])
                for i, line in enumerate(wrapped_text):
                    textsize = cv2.getTextSize(line, cv2.FONT_HERSHEY_DUPLEX, 1.75, 2)[0]
                    gap = textsize[1] + 10
                    y = org_x + int((frame.shape[0] + textsize[1]) / 2) + i * gap
                    # if i > 0:
                    #     y += 0
                    x = org_y + int((frame.shape[1] - textsize[1]) / 2)
                    draw_dummy.text((x, y), line.lstrip(), font=bottom_font, fill=(255, 255, 255))
    num_steps = 0
    quality = 80
    while num_steps < 20:
        webp.save_images(final_frames, save_path, fps=8, lossless=False, quality=quality)
        file_size = get_size(Path(save_path), unit='kb')
        if file_size <= max_size_kb or num_steps == 19:
            break
        os.remove(save_path)
        quality -= 10
        if quality == 0:
            quality = 80
    return Path(save_path)



if __name__ == '__main__':
    event_type = 'wicket'
    # filepath = 'data/a-rz--cricket--tg1743902326068002866/highlights/a-rz--cricket--tg1743902326068002866/preview/1718029931-1718029954.webp'
    top_text = u'IND vs AUS'
    bottom_text = 'Taskin Ahmed to Aiden Markram: <b>Bowled!</b>'
    filepath = 'data\\a-rz--cricket--fg1743893164307169311\highlights\\a-rz--cricket--fg1743893164307169311\clips\\1718640645-1718640714.mp4'
    # text = 'Taskin Ahmed to Aiden Markram: <b>Bowled!</b>'

    # save_path = f'data/a-rz--cricket--RD1772569428203044891/highlights/a-rz--cricket--RD1772569428203044891/preview/1713622538-1713622554-{event_type}.webp'
    path = apply_overlay_to_clip(filepath, event_type, text=bottom_text)
    # path = apply_overlay_to_preview(filepath, event_type, bottom_text=bottom_text, top_text=top_text)
    print(path)