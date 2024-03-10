from datetime import datetime
from pathlib import Path
import pytz


PRIORITY_EVENTS = [
    'goal',
    'card',
    'foul',
    'penalty'
]


def convert_unix_to_ist(unix_timestamp):
    # Convert the timestamp to datetime
    dt = datetime.fromtimestamp(unix_timestamp)
    # Create a timezone object for IST
    ist = pytz.timezone('Asia/Kolkata')
    # Localize the datetime to IST
    ist_dt = dt.replace(tzinfo=pytz.utc).astimezone(ist)
    return ist_dt

def get_confirmed_highlights(dir_path:Path, timeline:dict):
    # confirmed = []
    key_to_use = 'created'
    if key_to_use not in timeline['data']:
        key_to_use = 'at'
    if key_to_use not in timeline['data']:
        key_to_use = 'updated'
    if not timeline['event'] in PRIORITY_EVENTS:
        return False
    # try:
    event_unix = int(timeline['data'][key_to_use])
    # except KeyError:

        # event_unix = int(timeline['data']['at'])
    for path in dir_path.rglob('*.mp4'):
        name = path.stem
        start_unix, end_unix = name.split('-')
        start_unix = int(start_unix)
        end_unix = int(end_unix)
        if start_unix <= event_unix <= end_unix:
            # confirmed.append(path)
            yield path
    # return confirmed
