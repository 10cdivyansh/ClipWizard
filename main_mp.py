# main.py
import time
import multiprocessing
from pathlib import Path
from stream import Streamer
from highlight import Video2Highlight
from wrapper.football import FootballApi

def worker1(interval, queue:multiprocessing.Queue, run_flag:multiprocessing.Value):
    streamer_obj = Streamer()
    for _ in range(5):
        filepath = streamer_obj.record(interval)
        print('Recorded: ',filepath)
        # add to queue and process highlights
        queue.put(filepath)
        time.sleep(1)
    run_flag.value = False

def worker2(queue:multiprocessing.Queue, run_flag:multiprocessing.Value):
    highlight_obj = Video2Highlight()
    while run_flag.value:
        # global highlight_obj
        filepath = queue.get()
        print('Processing: ', filepath)
        highlight_obj.create_highlights_from_video(Path(filepath), write_metadata=True)

def worker3(obj, match_key):
    api_obj = FootballApi()
    # should trigger recording
    # for every timeline determine if its highlight and there exists a highlight clip scraped
        # if highlight and no clip, create one from original screen_recording
    # stop after match has ended
    pass



# def wrapper1(interval, queue):
#     for _ in range(5):
#         filepath = streamer_obj.record(interval=interval)
#         print('Recorded: ',filepath)
#         # add to queue and process highlights
#         queue.put(filepath)

# def wrapper2(queue):



if __name__ == "__main__":
    # Create instances of your classes
    # global streamer_obj
    # global highlight_obj
    # streamer_obj = Streamer()
    # highlight_obj = Video2Highlight()
    # api_obj = FootballApi()

    # Create a Queue
    queue = multiprocessing.Queue()
    run_flag = multiprocessing.Value('I', True)
    # Create processes
    p1 = multiprocessing.Process(target=worker1, args=(120, queue, run_flag))
    p2 = multiprocessing.Process(target=worker2, args=(queue, run_flag))
    # p3 = multiprocessing.Process(target=worker3, args=(api_obj, queue))

    # Start processes
    p1.start()
    p2.start()
    # p3.start()

    # if not p1.is_alive():
    #     p2.kill()
    
    # Join processes
    p1.join()
    p2.join()
    # p3.join()
