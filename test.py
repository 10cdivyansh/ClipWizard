# main.py
import sys
import time
import logging
import multiprocessing
from pathlib import Path
from stream import Streamer
from datetime import datetime
from highlight import Video2Highlight
from wrapper.football import FootballApi
from util import get_confirmed_highlights

logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger(__name__)

def worker1(interval, process_queue:multiprocessing.Queue, run_flag, pause_flag, recordings_dir, start_timestamp):
    # print(recordings_dir.value.decode("utf-8"))
    streamer_obj = Streamer(recordings_dir=recordings_dir.value.decode("utf-8"))
    # print(pause_flag.value)
    curr_timestamp = int(datetime.now().timestamp())
    while True:
        if curr_timestamp < start_timestamp:
            # match not started
            continue
    # for _ in range(5):
        # logger.info('Inside run recording loop')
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

def worker2(match_key, process_queue:multiprocessing.Queue, run_flag:multiprocessing.Value, pause_flag:multiprocessing.Value, clips_dir):
    highlight_obj = Video2Highlight(root_dir=clips_dir.value.decode('utf-8'))
    run_once = False
    while True:# and not process_queue.empty():
        # print(list(process_queue))
        # global highlight_obj
        filepath = process_queue.get()
        logger.info('Processing: ' + str(filepath))
        highlight_obj.create_highlights_from_video(Path(filepath), match_key=match_key, write_metadata=True)
        if not run_flag.value and pause_flag.value and run_once:
            break

def worker3(match_key, run_flag, pause_flag, clips_dir, upload_queue:multiprocessing.Queue, session, response_dir):
    response_dir = Path(response_dir.value.decode('utf-8'))
    api_obj = FootballApi(response_save_dir=response_dir)
    timelines = api_obj.get_live_match_feed(match_key, save=True)
    clips_dir = Path(clips_dir.value.decode("utf-8"))
    # should trigger recording
    # prev_session = 'first_half'
    for timeline in timelines:
        logger.info(timeline)
        current_session = timeline['session']
        if timeline['comment'] == "First half started":
            # start recording and don't pause
            logger.info("First half started")
            run_flag.value = True
            pause_flag.value = False
            continue
        if timeline['comment'] == "First half ended":
            # continue recording but pause
            logger.info("First half ended")
            run_flag.value = True
            pause_flag.value = True
            continue
        # if timeline['comment'] == "Second half started":
        if timeline['comment'] == "Second half started" or current_session != session:
            # continue recording and unpause
            logger.info("Second half started")
            session = current_session
            run_flag.value = True
            pause_flag.value = False
            continue
        if timeline['comment'] == "Second half ended":
            # stop recording and pause
            logger.info(timeline['comment'])
            pause_flag.value = True
            run_flag.value = False
            continue
        if not run_flag.value and not pause_flag.value:
            logger.info('Match has not started or has ended.')
        confirmed_highlights = get_confirmed_highlights(clips_dir, timeline)
        for confirmed_highlight_path in confirmed_highlights:
            logger.info('Confirmed highlight: ', confirmed_highlight_path)
            upload_queue.put(confirmed_highlight_path)
        logger.info(run_flag.value)
        logger.info(pause_flag.value)
    # if not run_flag.value:
    #     return
        
    # for every timeline determine if its highlight and there exists a highlight clip scraped
        # if highlight and no clip, create one from original screen_recording
    # stop after match has ended



# def wrapper1(interval, queue):
#     for _ in range(5):
#         filepath = streamer_obj.record(interval=interval)
#         print('Recorded: ',filepath)
#         # add to queue and process highlights
#         queue.put(filepath)

# def wrapper2(queue):



if __name__ == "__main__":
    # Create instances of your classes
    # manager = multiprocessing.Manager()
    MATCH_KEY = 1675452824412098573
    START_EPOCH = 1710075600
    ROOT_DIR = multiprocessing.Array('c', bytes(str(Path('data') / str(MATCH_KEY)), 'utf-8'))
    RESPONSE_SAVE_DIR = multiprocessing.Array('c', bytes(str(Path(ROOT_DIR.value.decode('utf-8')) / 'response'), 'utf-8'))
    RECORDINGS_DIR = multiprocessing.Array('c', bytes(str(Path(ROOT_DIR.value.decode('utf-8')) / 'recordings'), 'utf-8'))
    HIGHLIGHTS_DIR = multiprocessing.Array('c', bytes(str(Path(ROOT_DIR.value.decode('utf-8')) / 'highlights'), 'utf-8'))
    # print(RECORDINGS_DIR.value)
    # Create a Queue
    processing_queue = multiprocessing.Queue()
    upload_queue = multiprocessing.Queue()
    run_flag = multiprocessing.Value('i', False)
    pause_flag = multiprocessing.Value('i', False)
    DURATION = 120
    SESSION = 'first_half'
    
    # Create processes
    p1 = multiprocessing.Process(target=worker1, args=(DURATION, processing_queue, run_flag, pause_flag, RECORDINGS_DIR, START_EPOCH))
    p2 = multiprocessing.Process(target=worker2, args=(MATCH_KEY, processing_queue, run_flag, pause_flag, HIGHLIGHTS_DIR))
    p3 = multiprocessing.Process(target=worker3, args=(MATCH_KEY, run_flag, pause_flag, HIGHLIGHTS_DIR, upload_queue, SESSION, RESPONSE_SAVE_DIR))

    # Start processes
    p1.start()
    p2.start()
    p3.start()

    # if not p1.is_alive():
    #     p2.kill()
    
    # Join processes
    p1.join()
    p2.join()
    p3.join()


# https://prod-sports-eng.jiocinema.com/hls/live/2100297/hd_akamai_iosmob_avc_eng_indvseng_test05day01070324/master.m3u8?hdnts=st=1709805781~exp=1709807581~acl=/*~id=70cb9ec9ab03406d84dd10b9dd92a91b~data=rqId=34d36a19-075e-4705-ab7e-8fb57b25330d~hmac=de7509ab6633d03fa47c50977c6e30a9f37e71910d480a3365657e30228d725e&ads.deviceid=3bf520f4-7e93-4015-ab99-21ddfbf0cc32
