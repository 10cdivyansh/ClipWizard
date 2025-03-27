# main.py
import os
import sys
import time
import yaml
import logging
import multiprocessing
from pathlib import Path
from stream import Streamer
from highlight import Video2Highlight
from wrapper.upload import UploadWrapper
from util import create_preview_with_branding, create_clip_with_branding

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger(__name__)

def worker1(
        process_queue:multiprocessing.Queue, 
        run_flag, 
        pause_flag, 
        recordings_dir, 
        config
    ):
    print(recordings_dir.value.decode("utf-8"))
    streamer_obj = Streamer(
        config,
        recordings_dir=recordings_dir.value.decode("utf-8")
    )
    # print(pause_flag.value)
    # curr_timestamp = int(datetime.now().timestamp())
    while True:
    # for _ in range(1):
        # if curr_timestamp < start_timestamp:
        #     # match not started
        #     continue
        # time.sleep(50)
        if run_flag.value and pause_flag.value:
            logger.info('Recording paused...')
            continue
        if run_flag.value and not pause_flag.value:
            # print('Reccording')
            filepath = streamer_obj.record()
            if config['stream']['connection']['host'] == 'host.docker.internal':
                filepath = os.path.relpath(filepath.replace('\\', '/'), config['projectDir'].replace('\\', '/'))
            logger.info('Recorded: ' + str(filepath))
            # add to queue and process highlights
            process_queue.put(filepath)
            time.sleep(1)
            continue
        if not run_flag.value and pause_flag.value:
            break
    # run_flag.value = False

def worker2( 
        config,
        process_queue:multiprocessing.Queue, 
        upload_queue:multiprocessing.Queue, 
        clips_dir
    ):
    clips_dir_path = Path(clips_dir.value.decode('utf-8'))
    highlight_obj = Video2Highlight(clips_dir_path, config)
    upload_obj = UploadWrapper(config)
    # run_once = False
    while True:# and not process_queue.empty():
        filepath = process_queue.get()
        logger.info('Processing: ' + str(filepath))
        paths = highlight_obj.create_highlights_from_video(Path(filepath), write_metadata=True)
        # for path, preview_path in zip(clips_dir_path.rglob('*.mp4'), clips_dir_path.rglob('*.webp')):
        tags = [f"sports_{config['matchKey']}"]
        if config['upload']['bobble']['isTrending']:
            tags.append('trending')
        for clip_path, preview_path in paths:
            if not config['upload']['campaignIds'] or len(config['upload']['campaignIds']) < 0:
                # upload original clips and pass brand_id as None
                preview_save_path = preview_path.with_suffix('.webp')
                create_preview_with_branding(preview_path, None, preview_save_path)
                payload = upload_obj.convert_to_payload(
                    clip_path=clip_path,
                    preview_path=preview_save_path,
                    share_text=config['upload']['bobble']['shareText'],
                    brand_campaign_id=None,
                    category_id=config['upload']['bobble']['categoryId'],
                    tags=tags,
                    aspect_ratio=config['upload']['bobble']['aspectRatio']
                )
                # add payload to upload queue
                upload_queue.put({'filename': clip_path.name, 'payload':payload})
                continue
            for brand_id in config['upload']['campaignIds']:
                save_dir: Path = clips_dir_path / str(config['matchKey']) / 'branding' / f'id_{brand_id}'
                preview_dir = save_dir / 'preview'
                clips_dir = save_dir/ 'clips'
                preview_dir.mkdir(parents=True, exist_ok=True)
                clips_dir.mkdir(parents=True, exist_ok=True)
                preview_save_path = preview_dir / preview_path.name.replace('.mp4', '.webp')
                clip_save_path = clips_dir / clip_path.name
                create_preview_with_branding(preview_path, brand_id, preview_save_path)
                logger.info(f'Generated highlight with branding {clip_save_path.name}')
                create_clip_with_branding(clip_path, brand_id, clip_save_path)
                logger.info(f'Generated highlight preview with branding {preview_save_path.name}')
                # create payload
                payload = upload_obj.convert_to_payload(
                    clip_path=clip_save_path,
                    preview_path=preview_save_path,
                    share_text=config['upload']['bobble']['shareText'],
                    brand_campaign_id=brand_id,
                    category_id=config['upload']['bobble']['categoryId'],
                    tags=tags,
                    aspect_ratio=config['upload']['bobble']['aspectRatio']
                )
                # add payload to upload queue
                upload_queue.put({'filename': clip_path.name, 'payload':payload})
        # if not run_flag.value and pause_flag.value and run_once:
        #     break

def worker3(upload_queue):
    upload_obj = UploadWrapper()
    while True:
        payload = upload_queue.get()
        # pass to upload
        content_id, status = upload_obj.upload_to_bucket(payload['payload'])
        if not status:
            logger.info(f'Could not upload content: {payload["filename"]}')
        else:
            logger.info(f'Uploaded successfully with content id: {content_id}')
    # payload['content_id'] = content_id
    # write payload to csv file (without b64 and bearer auth)




if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        CONFIG = yaml.safe_load(f)
    print(yaml.safe_dump(CONFIG, indent=2))
    MATCH_KEY = CONFIG['matchKey'] # dummy
    START_EPOCH = CONFIG['stream']['recording']['startEpoch']
    DURATION = CONFIG['stream']['recording']['recordingDuration']
    # print(CONFIG['upload']['bobble'])
    CATEGORY_ID = CONFIG['upload']['bobble']['categoryId']
    
    SHARE_TEXT = CONFIG['upload']['bobble']['shareText']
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
    upload_queue = multiprocessing.Queue()
    run_flag = multiprocessing.Value('i', True)
    pause_flag = multiprocessing.Value('i', False)

    
    # Create processes
    p1 = multiprocessing.Process(target=worker1, args=(processing_queue, run_flag, pause_flag, RECORDINGS_DIR, CONFIG))
    p2 = multiprocessing.Process(target=worker2, args=(CONFIG, processing_queue, upload_queue, HIGHLIGHTS_DIR))
    if CONFIG['upload']['bobble']['flag']:
        logger.info('Upload flag set to True')
        p3 = multiprocessing.Process(target=worker3, args=(upload_queue,))

    # Start processes
    p1.start()
    p2.start()
    if CONFIG['upload']['bobble']['flag']:
        p3.start()

    # if not p1.is_alive():
    #     p2.kill()
    
    # Join processes
    p1.join()
    p2.join()
    if CONFIG['upload']['bobble']['flag']:
        p3.join()
