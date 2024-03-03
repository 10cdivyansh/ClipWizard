from detect import Video2Highlight
from stream import Streamer
# import queue
import time


if __name__ == '__main__':
    streamer_obj = Streamer()
    highlight_obj = Video2Highlight()

    while True: # define proper exit condition
        path = streamer_obj.record(300)
        highlight_obj.generate_clips_from_video(path)