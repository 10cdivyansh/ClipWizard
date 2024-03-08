# from detect import Video2Highlight
# from stream import Streamer
# # import queue
# import time


# if __name__ == '__main__':
#     streamer_obj = Streamer()
#     highlight_obj = Video2Highlight()

#     while True: # define proper exit condition
#         path = streamer_obj.record(300)
#         highlight_obj.generate_clips_from_video(path)

from wrapper.football import FootballApi
import json

if __name__ == '__main__':
    api = FootballApi()
    response = api.get_match_id_from_teams('A', 'B', '2024-03')
    with open('response\\tournament_live_matches-isl.json', 'w') as f:
        json.dump(response, f, indent=2)
    # match_key = '1673625199481851936'
    # timelines = api.get_live_match_feed(match_key, save=False)
    # for timeline in timelines:
    #     print(timeline)
    #     print()

    # time = "2018-06-18T23:00:00"
    # new_time = FootballApi.gmt_to_ist(time)
    # print(time, new_time)