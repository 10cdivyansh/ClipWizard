# script for cricket highlight detection with roanuz api support
import os
os.environ["KMP_DUPLICATE_LIB_OK"]="TRUE"
os.environ['OPENCV_LOG_LEVEL'] = 'FATAL'


import sys
import time
import yaml
import queue
import logging
import multiprocessing
from pathlib import Path
from stream import Streamer
from datetime import datetime
from highlight_ocr import Video2Highlight
from wrapper.upload import UploadWrapper
from wrapper.cricket import CricketApi
from util import (
    create_preview_with_branding, 
    create_clip_with_branding, 
    is_confirmed_highlight,
    get_share_text
)
from concat import (
    apply_overlay_to_clip,
    apply_overlay_to_preview
)

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger(__name__)

def worker1(
        process_queue:multiprocessing.Queue, 
        run_flag, 
        pause_flag, 
        recordings_dir, 
        config
    ):
    # print(recordings_dir.value.decode("utf-8"))
    streamer_obj = Streamer(
        config,
        recordings_dir=recordings_dir.value.decode("utf-8")
    )
    # print(pause_flag.value)
    # while True:
    while run_flag.value:
    # for _ in range(1):
        curr_timestamp = int(datetime.now().timestamp())
        if curr_timestamp < int(config['stream']['recording']['startEpoch']):
            # match not started
            continue
        if run_flag.value and pause_flag.value:
            logger.info('Recording paused...')
            continue
        if run_flag.value and not pause_flag.value:
            # print('Reccording')
            filepath = streamer_obj.record(rerun=config['stream']['recording']['rewriteAfterRecording'])
            if config['stream']['connection']['host'] == 'host.docker.internal' and not config['stream']['recording']['rewriteAfterRecording']:
                filepath = os.path.relpath(filepath.replace('\\', '/'), config['projectDir'].replace('\\', '/'))
            logger.info('Recorded: ' + str(filepath))
            # add to queue and process highlights
            process_queue.put(filepath)
            time.sleep(1)
            continue
        if not run_flag.value and pause_flag.value:
            break
    # run_flag.value = False
    logger.info('Stopping recording process...')

def worker2(
        config, 
        process_queue:multiprocessing.Queue, 
        confirmation_queue:multiprocessing.Queue,  
        clips_dir,
        run_flag:multiprocessing.Value
    ):
    clips_dir = Path(clips_dir.value.decode('utf-8'))
    highlight_obj = Video2Highlight(clips_dir, config)
    # while True:# and not process_queue.empty():
    while run_flag.value:
        filepath = process_queue.get()
        logger.info('Processing: ' + str(filepath))
        # start = time.time()
        paths = highlight_obj.create_highlights_from_video(Path(filepath), write_metadata=True)
        # end = time.time()
        # logger.info(f'******** Time taken for generating highlights: {end-start} seconds ********')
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
        for clip_path, preview_path, event in paths:
            confirmation_queue.put((str(clip_path), str(preview_path), event))
    logger.info('Stopping highlight generation process...')

def worker3(
        config, 
        clips_dir, 
        response_dir, 
        confirmation_queue:multiprocessing.Queue,
        upload_queue:multiprocessing.Queue,
        run_flag:multiprocessing.Value
    ):
    # check for confirmed highlights thru api
    response_dir = Path(response_dir.value.decode('utf-8'))
    api_obj = CricketApi(config, response_save_dir=response_dir)
    clips_dir = Path(clips_dir.value.decode("utf-8"))
    logger.info('#'*100)
    confirmed_timelines = []
    while True:
        clip_path, preview_path, event = confirmation_queue.get()
        time.sleep(10)
        logger.info('*'*100)

        timelines, status_code, match_status = api_obj.get_live_match_feed(save=True)
        # match_status is true if ongoing, false if completed
        if match_status==False:
            run_flag.value = False
            logger.info('Match has ended, stopping...')
            upload_queue.put(None)
            break
        is_highlight = False
        clip_path = Path(clip_path)
        preview_path = Path(preview_path)
        # print(clip_path.name)
        comment = ''
        for _, timeline in timelines:
            if timeline['key'] in confirmed_timelines:
                # if a highlight for this timeline is already uploaded, go to next clip
                logger.info(f'Highlight already present for key: {timeline["key"]} confirmed: {confirmed_timelines}')
                # continue
            is_highlight = is_confirmed_highlight(clip_path, timeline, 'cricket', event, offset=config['highlight']['offset'])
            # print('\t', timeline)
            if is_highlight:
                logger.info(timeline)
                logger.info('Confirmed '+str(clip_path.name))
                confirmed_timelines.append(timeline['key'])
                comment = timeline['comment']
                break
        if not is_highlight:
            # not a highlight, carry on
            logger.info('Not a highlight: '+str(clip_path.name))
            continue
        # is highlight, add to upload_queue
        upload_queue.put((str(clip_path), str(preview_path), comment))
    logger.info('Stopping highlight confirmation process...')


def worker4(
        config,
        upload_queue,
        clips_dir: multiprocessing.Array
    ):
    upload_obj = UploadWrapper(config=config)
    clips_dir_path = Path(clips_dir.value.decode("utf-8"))
    while True:
        try:
            clip_path, preview_path, comment = upload_queue.get()
        # except queue.Empty:
        #     break
        except TypeError:
            # match has ended, queue had element of NoneType
            break
        clip_path = Path(clip_path)
        preview_path = Path(preview_path)
        if not config['upload']['campaignIds'] or len(config['upload']['campaignIds']) < 0:
            # upload original clips and pass brand_id as None
            preview_save_path = preview_path.with_suffix('.webp')
            # start = time.time()
            create_preview_with_branding(preview_path, None, preview_save_path)
            if config['upload']['overlay']['flag']:
                # add overlay to preview and clip
                shareText, event = get_share_text(config, comment, 'bobble')
                event = event.lower()
                if event == 'bowled' or event == 'lbw':
                    event = 'wicket'
                preview_save_path = apply_overlay_to_preview(
                    preview_save_path, 
                    event, 
                    top_text=f"{config['team1']} vs {config['team2']}",
                    bottom_text=comment
                )
                clip_path = apply_overlay_to_clip(clip_path, event, text=comment)
            # end = time.time()
            # logger.info(f'******** Time taken for post processing: {end-start} seconds ********')
            if config['upload']['bobble']['flag']:
                # start = time.time()
                tags = [f"sports_{config['matchKey']}"]
                if config['upload']['bobble']['isTrending']:
                    tags.append('trending')
                shareText, event = get_share_text(config, comment, 'bobble')
                event = event.lower()
                payload = upload_obj.convert_to_payload(
                    clip_path=clip_path,
                    preview_path=preview_save_path,
                    share_text=shareText,
                    brand_campaign_id=None,
                    category_id=config['upload']['bobble']['categoryId'],
                    tags=tags,
                    aspect_ratio=config['upload']['bobble']['aspectRatio']
                )
                content_id, status = upload_obj.upload_to_bucket(payload, 'bobble')
                if not status:
                    logger.info(f'Could not upload content to bobble: {clip_path.stem}')
                else:
                    logger.info(f'Uploaded successfully to bobble with content id: {content_id}')
                # end = time.time()
                # logger.info(f'******** Time taken for uploading to bobble: {end-start} seconds ********')
            if config['upload']['mint']['flag']:
                # start = time.time()
                tags = [f"sports_{config['matchKey']}"]
                if config['upload']['mint']['isTrending']:
                    tags.append('trending')
                shareText, event = get_share_text(config, comment, 'mint')
                event = event.lower()
                payload = upload_obj.convert_to_payload(
                    clip_path=clip_path,
                    preview_path=preview_save_path,
                    share_text=shareText,
                    brand_campaign_id=None,
                    category_id=config['upload']['mint']['categoryId'],
                    tags=tags,
                    aspect_ratio=config['upload']['mint']['aspectRatio'],
                    min_app_version=config['upload']['mint']['minAppVersion'],
                    enable_share_text=config['upload']['mint']['enableShareText']
                )
                content_id, status = upload_obj.upload_to_bucket(payload, 'mint')
                if not status:
                    logger.info(f'Could not upload content to mint: {clip_path.stem}')
                else:
                    logger.info(f'Uploaded successfully to mint with content id: {content_id}')
                # end = time.time()
                # logger.info(f'******** Time taken for uploading to mint: {end-start} seconds ********')
        else:
            for brand_id in config['upload']['campaignIds']:
                save_dir: Path = clips_dir_path / str(config['matchKey']) / 'branding' / f'id_{brand_id}'
                preview_dir = save_dir / 'preview'
                clips_dir = save_dir / 'clips'
                preview_dir.mkdir(parents=True, exist_ok=True)
                clips_dir.mkdir(parents=True, exist_ok=True)
                preview_save_path = preview_dir / preview_path.name.replace('.mp4', '.webp')
                clip_save_path = clips_dir / clip_path.name
                create_preview_with_branding(preview_path, brand_id, preview_save_path)
                create_clip_with_branding(clip_path, brand_id, clip_save_path)
                if config['upload']['bobble']['flag']:
                    tags = [f"sports_{config['matchKey']}"]
                    if config['upload']['bobble']['isTrending']:
                        tags.append('trending')
                    shareText, event = get_share_text(config, comment, 'bobble')
                    event = event.lower()
                    payload = upload_obj.convert_to_payload(
                        clip_path=clip_save_path,
                        preview_path=preview_save_path,
                        share_text=shareText,
                        brand_campaign_id=None,
                        category_id=config['upload']['categoryId'],
                        tags=tags,
                        aspect_ratio=config['upload']['aspectRatio']
                    )
                    content_id, status = upload_obj.upload_to_bucket(payload, 'bobble')
                    if not status:
                        logger.info(f'Could not upload content: {clip_path.stem}')
                    else:
                        logger.info(f'Uploaded successfully with content id: {content_id}')
                if config['upload']['mint']['flag']:
                    tags = [f"sports_{config['matchKey']}"]
                    if config['upload']['mint']['isTrending']:
                        tags.append('trending')
                    shareText, event = get_share_text(config, comment, 'mint')
                    event = event.lower()
                    payload = upload_obj.convert_to_payload(
                        clip_path=clip_save_path,
                        preview_path=preview_save_path,
                        share_text=shareText,
                        brand_campaign_id=None,
                        category_id=config['upload']['categoryId'],
                        tags=tags,
                        aspect_ratio=config['upload']['aspectRatio'],
                        min_app_version=config['upload']['mint']['minAppVersion'],
                        enable_share_text=config['upload']['mint']['enableShareText']
                    )
                    content_id, status = upload_obj.upload_to_bucket(payload, 'mint')
                    if not status:
                        logger.info(f'Could not upload content: {clip_path.stem}')
                    else:
                        logger.info(f'Uploaded successfully with content id: {content_id}')
    logger.info('Stopping highlight upload process...')
    # payload['content_id'] = content_id
    # write payload to csv file (without b64 and bearer auth)




if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        CONFIG = yaml.safe_load(f)
    print(yaml.safe_dump(CONFIG, indent=2))
    MATCH_KEY = CONFIG['matchKey'] # dummy
    START_EPOCH = CONFIG['stream']['recording']['startEpoch']
    DURATION = CONFIG['stream']['recording']['recordingDuration']
    # CATEGORY_ID = CONFIG['upload']['categoryId']
    # SHARE_TEXT = CONFIG['upload']['shareText']
    URL = CONFIG['stream']['recording']['sourceUrl']
    SCENE_NAME = CONFIG['stream']['recording']['sceneName']
    SOURCE_NAME = CONFIG['stream']['recording']['sourceName']
    DATA_DIR = CONFIG['rootDir']
    PROJECT_DIR = CONFIG['projectDir']
    ROOT_DIR = multiprocessing.Array('c', bytes(str(Path(DATA_DIR) / str(MATCH_KEY)), 'utf-8'))
    RESPONSE_SAVE_DIR = multiprocessing.Array('c', bytes(str(Path(ROOT_DIR.value.decode('utf-8')) / 'response'), 'utf-8'))
    RECORDINGS_DIR = multiprocessing.Array('c', bytes(str(Path(PROJECT_DIR) / Path(ROOT_DIR.value.decode('utf-8')) / 'recordings').replace('/', '\\'), 'utf-8'))
    HIGHLIGHTS_DIR = multiprocessing.Array('c', bytes(str(Path(ROOT_DIR.value.decode('utf-8')) / 'highlights'), 'utf-8'))
    BRAND_IDS = CONFIG['upload']['campaignIds']
    # print(RECORDINGS_DIR.value)
    # Create a Queue
    processing_queue = multiprocessing.Queue()
    confirmation_queue = multiprocessing.Queue()
    upload_queue = multiprocessing.Queue()
    run_flag = multiprocessing.Value('i', True)
    pause_flag = multiprocessing.Value('i', False)

    
    # Create processes
    p1 = multiprocessing.Process(target=worker1, args=(processing_queue, run_flag, pause_flag, RECORDINGS_DIR, CONFIG))
    p2 = multiprocessing.Process(target=worker2, args=(CONFIG, processing_queue, confirmation_queue, HIGHLIGHTS_DIR, run_flag))
    p3 = multiprocessing.Process(target=worker3, args=(CONFIG, HIGHLIGHTS_DIR, RESPONSE_SAVE_DIR, confirmation_queue, upload_queue, run_flag))
    if CONFIG['upload']['bobble']['flag'] or CONFIG['upload']['mint']['flag']:
        logger.info('Upload flag set to True')
        p4 = multiprocessing.Process(target=worker4, args=(CONFIG, upload_queue, HIGHLIGHTS_DIR))

    # Start processes
    p1.start()
    p2.start()
    p3.start()
    if CONFIG['upload']['bobble']['flag'] or CONFIG['upload']['mint']['flag']:
        p4.start()
    
    # Join processes
    p1.join()
    p2.join()
    p3.join()
    if CONFIG['upload']['bobble']['flag'] or CONFIG['upload']['mint']['flag']:
        p4.join()
