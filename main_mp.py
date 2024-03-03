from multiprocessing import Process, Queue
import multiprocessing
from detect import Video2Highlight
from stream import Streamer
# import queue
import time

# class Runner:
#     def __init__(self) -> None:
#         self.q = Queue()

#     def run_recording(self, obj:Streamer, interval):
#         # while True: # use better condition
#         for _ in range(5):
#             path = obj.record(interval=interval)
#             print('Video written to ', path)
#             self.q.put(path)

#     def run_highlight(self, obj:Video2Highlight):
#         exit_condition = False
#         # retries = 0
#         timeout = 120
#         start_time = time.time()
#         while not exit_condition:
#             if not self.q.empty():
#                 # retries += 1
#                 path = self.q.get()
#                 print('Running highlight detection for ', path)
#                 obj.generate_clips_from_video(path)
#                 start_time = time.time()
#             else:
#                 end_time = time.time()
#                 if end_time - start_time > timeout:
#                     exit_condition = True

# def run_recording(obj:Streamer, q:Queue, interval):
def run_recording(args):
    # while True: # use better condition
    for _ in range(5):
        path = args[0].record(interval=args[2])
        print('Video written to ', path)
        args[1].put(path)

# def run_highlight(obj:Video2Highlight, q:Queue):
def run_highlight(args):
    exit_condition = False
    # retries = 0
    timeout = 120
    start_time = time.time()
    while not exit_condition:
        if not args[1].empty():
            # retries += 1
            path = args[1].get()
            print('Running highlight detection for ', path)
            args[0].generate_clips_from_video(path)
            start_time = time.time()
        else:
            end_time = time.time()
            if end_time - start_time > timeout:
                exit_condition = True


if __name__ == '__main__':
    q = Queue()
    # runner = Runner()
    try:
        multiprocessing.set_start_method('spawn')
    except RuntimeError:
        pass
    streamer_obj = Streamer()
    highlight_obj = Video2Highlight()

    with multiprocessing.get_context('spawn').Pool() as _:
        producer_thread = Process(target=run_recording, args=(streamer_obj, q, 10))
        consumer_thread = Process(target=run_highlight, args=(highlight_obj, q))

    producer_thread.start()
    consumer_thread.start()

    # Wait for both processes to finish
    producer_thread.join()
    consumer_thread.join()