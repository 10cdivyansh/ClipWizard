# script for cricket highlight detection with roanuz api support

import sys
import time
import logging
import multiprocessing
from pathlib import Path
from stream import Streamer
from datetime import datetime
from highlight import Video2Highlight
from wrapper.upload import UploadWrapper
from wrapper.cricket import CricketApi
from util import (
    create_preview_with_branding, 
    create_clip_with_branding, 
    is_confirmed_highlight
)

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger(__name__)

def worker1(
        interval, 
        process_queue:multiprocessing.Queue, 
        run_flag, 
        pause_flag, 
        recordings_dir, 
        start_timestamp, 
        url, 
        scene_name, 
        source_name
    ):
    # print(recordings_dir.value.decode("utf-8"))
    streamer_obj = Streamer(
        source_url=url,
        scene_name=scene_name,
        source_name=source_name,
        recordings_dir=recordings_dir.value.decode("utf-8")
    )
    # print(pause_flag.value)
    while True:
        curr_timestamp = int(datetime.now().timestamp())
        if curr_timestamp < start_timestamp:
            # match not started
            time.sleep(5)
            continue
        if run_flag.value and pause_flag.value:
            logger.info('Recording paused...')
            continue
        if run_flag.value and not pause_flag.value:
            # print('Reccording')
            filepath = streamer_obj.record(interval)
            logger.info('Recorded: ' + str(filepath))
            # add to queue and process highlights
            process_queue.put(filepath)
            time.sleep(1)
            continue
        if not run_flag.value and pause_flag.value:
            break
    # run_flag.value = False
    # recordings_dir = Path(recordings_dir.value.decode("utf-8"))
    # paths = recordings_dir.rglob('*.mp4')
    # for path in paths:
    #     process_queue.put(path)

def worker2(
        match_key, 
        process_queue:multiprocessing.Queue, 
        confirmation_queue:multiprocessing.Queue,  
        clips_dir
    ):
    highlight_obj = Video2Highlight(root_dir=clips_dir.value.decode('utf-8'))
    # clips_dir = Path(clips_dir.value.decode('utf-8'))
    while True:# and not process_queue.empty():
        filepath = process_queue.get()
        logger.info('Processing: ' + str(filepath))
        paths = highlight_obj.create_highlights_from_video(Path(filepath), match_key=match_key, write_metadata=True)
        # print(clips_dir, clips_dir.with_stem('preview'))
        # clips_dir = Path(clips_dir.value.decode('utf-8')) / str(match_key) / 'clips'
        # paths = [
        #     (clip_path, preview_path) for clip_path, preview_path in
        #     zip(
        #         clips_dir.rglob('*.mp4'),
        #         clips_dir.with_stem('preview').rglob('*.webp')
        #     )
        # ]
        # print(paths)
        # aaa
        for clip_path, preview_path in paths:
            confirmation_queue.put((str(clip_path), str(preview_path)))

def worker3(
        match_key, 
        clips_dir, 
        response_dir, 
        confirmation_queue:multiprocessing.Queue,
        upload_queue:multiprocessing.Queue,
    ):
    # check for confirmed highlights thru api
    response_dir = Path(response_dir.value.decode('utf-8'))
    api_obj = CricketApi(response_save_dir=response_dir)
    clips_dir = Path(clips_dir.value.decode("utf-8"))
    confirmed_timelines = []
    while True:
        clip_path, preview_path = confirmation_queue.get()
        time.sleep(10)
        timelines, status_code = api_obj.get_live_match_feed(match_key, save=True)
        is_highlight = False
        clip_path = Path(clip_path)
        preview_path = Path(preview_path)
        # print(clip_path.name)
        for _, timeline in timelines:
            if timeline['key'] in confirmed_timelines:
                # if a highlight for this timeline is already uploaded, go to next clip
                logger.info('Highlight already present for key: '+timeline['key'])
                continue
            is_highlight = is_confirmed_highlight(clip_path, timeline, 'cricket', offset=3)
            # print('\t', timeline)
            if is_highlight:
                logger.info(timeline)
                logger.info('Confirmed '+str(clip_path.name))
                confirmed_timelines.append(timeline['key'])
                break
        if not is_highlight:
            # not a highlight, carry on
            logger.info('Not a highlight: '+str(clip_path.name))
            continue
        # is highlight, add to upload_queue
        upload_queue.put((str(clip_path), str(preview_path)))


def worker4(
        upload_queue,
        match_key,
        brand_ids,
        share_text,
        category_id,
        clips_dir: multiprocessing.Array
    ):
    upload_obj = UploadWrapper()
    clips_dir_path = Path(clips_dir.value.decode("utf-8"))
    while True:
        clip_path, preview_path = upload_queue.get()
        clip_path = Path(clip_path)
        preview_path = Path(preview_path)
        if len(brand_ids) < 0:
            # upload original clips and pass brand_id as None
            payload = upload_obj.convert_to_payload(
                clip_path=clip_path,
                preview_path=preview_path,
                share_text=share_text,
                brand_campaign_id=-1,
                category_id=category_id,
                tags = [f'sports_{match_key}', 'trending']
            )
            content_id, status = upload_obj.upload_to_bucket(payload)
            if not status:
                logger.info(f'Could not upload content: {clip_path.stem}')
            else:
                logger.info(f'Uploaded successfully with content id: {content_id}')
        else:
            for brand_id in brand_ids:
                save_dir: Path = clips_dir_path / str(match_key) / 'branding' / f'id_{brand_id}'
                preview_dir = save_dir / 'preview'
                clips_dir = save_dir/ 'clips'
                preview_dir.mkdir(parents=True, exist_ok=True)
                clips_dir.mkdir(parents=True, exist_ok=True)
                preview_save_path = preview_dir / preview_path.name
                clip_save_path = clips_dir / clip_path.name
                create_preview_with_branding(preview_path, brand_id, preview_save_path)
                create_clip_with_branding(clip_path, brand_id, clip_save_path)
                # create payload
                payload = upload_obj.convert_to_payload(
                    clip_path=clip_save_path,
                    preview_path=preview_save_path,
                    share_text=share_text,
                    brand_campaign_id=brand_id,
                    category_id=category_id,
                    tags = [f'sports_{match_key}', 'trending']
                )
                content_id, status = upload_obj.upload_to_bucket(payload)
                if not status:
                    logger.info(f'Could not upload content: {payload["filename"]}')
                else:
                    logger.info(f'Uploaded successfully with content id: {content_id}')
    # payload['content_id'] = content_id
    # write payload to csv file (without b64 and bearer auth)




if __name__ == "__main__":
    # Create instances of your classes
    # manager = multiprocessing.Manager()
    MATCH_KEY = 'a-rz--cricket--CX1761250034177011757' # dummy
    START_EPOCH = 1711980000
    ROOT_DIR = multiprocessing.Array('c', bytes(str(Path('data') / str(MATCH_KEY)), 'utf-8'))
    RESPONSE_SAVE_DIR = multiprocessing.Array('c', bytes(str(Path(ROOT_DIR.value.decode('utf-8')) / 'response'), 'utf-8'))
    RECORDINGS_DIR = multiprocessing.Array('c', bytes(str(Path(ROOT_DIR.value.decode('utf-8')) / 'recordings'), 'utf-8'))
    HIGHLIGHTS_DIR = multiprocessing.Array('c', bytes(str(Path(ROOT_DIR.value.decode('utf-8')) / 'highlights'), 'utf-8'))
    BRAND_IDS = multiprocessing.Array('i', [1,])
    # print(RECORDINGS_DIR.value)
    # Create a Queue
    processing_queue = multiprocessing.Queue()
    confirmation_queue = multiprocessing.Queue()
    upload_queue = multiprocessing.Queue()
    run_flag = multiprocessing.Value('i', True)
    pause_flag = multiprocessing.Value('i', False)
    DURATION = 120
    # SESSION = 'first_half'
    CATEGORY_ID = 32
    SHARE_TEXT = "Follow IPL matches on Bobble AI Keyboard to get latest highlights, videos and memes: <Invite Link>"
    URL = 'https://www.jiocinema.com/sports/cricket/mumbai-indians-vs-rajasthan-royals/3931731'
    SCENE_NAME = 'highlight'
    SOURCE_NAME = 'jiocinema'

    
    # Create processes
    p1 = multiprocessing.Process(target=worker1, args=(DURATION, processing_queue, run_flag, pause_flag, RECORDINGS_DIR, START_EPOCH, URL, SCENE_NAME, SOURCE_NAME))
    p2 = multiprocessing.Process(target=worker2, args=(MATCH_KEY, processing_queue, confirmation_queue, HIGHLIGHTS_DIR))
    p3 = multiprocessing.Process(target=worker3, args=(MATCH_KEY, HIGHLIGHTS_DIR, RESPONSE_SAVE_DIR, confirmation_queue, upload_queue))
    p4 = multiprocessing.Process(target=worker4, args=(upload_queue, MATCH_KEY, BRAND_IDS, SHARE_TEXT, CATEGORY_ID, HIGHLIGHTS_DIR))

    # Start processes
    p1.start()
    p2.start()
    p3.start()
    p4.start()

    # if not p1.is_alive():
    #     p2.kill()
    
    # Join processes
    p1.join()
    p2.join()
    p3.join()
    p4.join()
