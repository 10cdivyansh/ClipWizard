# main.py
import time
import multiprocessing
from pathlib import Path
from stream import Streamer
from ctypes import c_char_p
from highlight import Video2Highlight
from wrapper.football import FootballApi
from util import get_confirmed_highlights

def worker1(interval, process_queue:multiprocessing.Queue, run_flag, pause_flag, recordings_dir):
    # print(recordings_dir.value.decode("utf-8"))
    streamer_obj = Streamer(recordings_dir=recordings_dir.value.decode("utf-8"))
    while run_flag.value:
        if pause_flag:
            continue
        filepath = streamer_obj.record(interval)
        print('Recorded: ',filepath)
        # add to queue and process highlights
        process_queue.put(filepath)
        time.sleep(1)
    # run_flag.value = False

def worker2(process_queue:multiprocessing.Queue, run_flag:multiprocessing.Value, clips_dir):
    highlight_obj = Video2Highlight(root_dir=clips_dir.value.decode('utf-8'))
    while run_flag.value or not process_queue.empty():
        # global highlight_obj
        filepath = process_queue.get()
        print('Processing: ', filepath)
        highlight_obj.create_highlights_from_video(Path(filepath), write_metadata=True)

def worker3(match_key, run_flag, pause_flag, clips_dir, upload_queue:multiprocessing.Queue):
    api_obj = FootballApi()
    timelines = api_obj.get_live_match_feed(match_key, save=True)
    clips_dir = Path(clips_dir.value.decode("utf-8"))
    # should trigger recording
    for timeline in timelines:
        if timeline['comment'] == "First half started":
            run_flag.value = True
        if timeline['comment'] == "First half ended":
            pause_flag.value = True
        if timeline['comment'] == "Second half started":
            pause_flag.value = False
        if timeline['comment'] == "Second half ended":
            run_flag.value = False
        confirmed_highlights = get_confirmed_highlights(clips_dir, timeline)
        for confirmed_highlight_path in confirmed_highlights:
            print('Confirmed highlight: ', confirmed_highlight_path)
            upload_queue.put(confirmed_highlight_path)
        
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
    manager = multiprocessing.Manager()
    MATCH_KEY = 123456789
    ROOT_DIR = manager.Array('c', bytes(str(Path('data') / str(MATCH_KEY)), 'utf-8'))
    RESPONSE_SAVE_DIR = manager.Array('c', bytes(str(ROOT_DIR / 'response'), 'utf-8'))
    RECORDINGS_DIR = manager.Array('c', bytes(str(ROOT_DIR / 'recordings'), 'utf-8'))
    HIGHLIGHTS_DIR = manager.Array('c', bytes(str(ROOT_DIR / 'recordings'), 'utf-8'))
    # print(RECORDINGS_DIR.value)
    # Create a Queue
    queue = manager.Queue()
    run_flag = manager.Value('I', False)
    pause_flag = manager.Value('I', False)
    
    # Create processes
    p1 = multiprocessing.Process(target=worker1, args=(10, queue, run_flag, pause_flag, RECORDINGS_DIR))
    p2 = multiprocessing.Process(target=worker2, args=(queue, run_flag))
    p3 = multiprocessing.Process(target=worker3, args=(MATCH_KEY, run_flag, pause_flag))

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
