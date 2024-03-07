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

def is_highlight(dir_path:Path, timeline:dict) -> bool:
    if not timeline['event'] in PRIORITY_EVENTS:
        return False
    event_unix = int(timeline['data']['at'])
    for path in dir_path.rglob('*.mp4'):
        name = path.stem
        _, start_unix, end_unix = name.split('_')
        start_unix = int(start_unix)
        end_unix = int(end_unix)
        if start_unix <= event_unix <= end_unix:
            return True
    return False
