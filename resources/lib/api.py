# -*- coding: utf-8 -*-
"""API vod.tvp.pl: zoznam kanálov, program a adresa streamu."""
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import xbmc

from resources.lib.common import fetch, log

API = 'https://vod.tvp.pl/api/products/'
PLATFORM = {'platform': 'BROWSER', 'lang': 'pl'}
CHANNELS = [
    (399723, 'TVP Polonia'),
    (399699, 'TVP Info'),
    (399731, 'TVP World'),
]


def call_api(path, params, timeout):
    url = API + path + '?' + urlencode({**PLATFORM, **params}, doseq=True)
    return json.loads(fetch(url, timeout)[1])


def current_programmes():
    """Práve vysielané relácie podľa ID kanála. Bez programu zoznam funguje ďalej."""
    now = datetime.now(timezone.utc)
    fmt = '%Y-%m-%dT%H:%M%z'
    result = {}
    try:
        programmes = call_api('lives/programmes', {
            'liveId[]': [channel_id for channel_id, _ in CHANNELS],
            'since': (now - timedelta(hours=4)).strftime(fmt),
            'till': (now + timedelta(hours=1)).strftime(fmt),
        }, timeout=8)
        for item in programmes:
            since, till = (datetime.fromisoformat(item[key]) for key in ('since', 'till'))
            if since <= now < till:
                result[item['live']['id']] = (item, since, till)
    except Exception as error:
        log(f'Failed to load the programme guide: {error!r}', xbmc.LOGWARNING)
    return result


def stream_url(channel_id):
    data = call_api(f'{channel_id}/videos/playlist', {'videoType': 'LIVE'}, timeout=20)
    url = data['sources']['HLS'][0]['src']
    return 'https:' + url if url.startswith('//') else url
