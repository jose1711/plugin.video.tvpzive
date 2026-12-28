# -*- coding: utf-8 -*-
"""TVP na żywo: kanály, ktoré vod.tvp.pl vysiela aj mimo Poľska."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode
from urllib.request import Request, urlopen

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin

API = 'https://vod.tvp.pl/api/products/'
PLATFORM = {'platform': 'BROWSER', 'lang': 'pl'}
CHANNELS = [
    (399723, 'TVP Polonia'),
    (399699, 'TVP Info'),
    (399731, 'TVP World'),
]

ADDON = xbmcaddon.Addon()
BASE_URL = sys.argv[0]
HANDLE = int(sys.argv[1])


def log(message, level=xbmc.LOGINFO):
    xbmc.log(f"[{ADDON.getAddonInfo('id')}] {message}", level)


def call_api(path, params, timeout):
    url = API + path + '?' + urlencode({**PLATFORM, **params}, doseq=True)
    with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=timeout) as response:
        return json.load(response)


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
        log(f'Program sa nepodarilo načítať: {error}', xbmc.LOGWARNING)
    return result


def list_channels():
    programmes = current_programmes()
    images = os.path.join(ADDON.getAddonInfo('path'), 'resources')
    for channel_id, name in CHANNELS:
        label, plot = name, ''
        if channel_id in programmes:
            item, since, till = programmes[channel_id]
            title = item.get('title') or ''
            times = f'{since.astimezone():%H:%M} – {till.astimezone():%H:%M}'
            label = f'{name}  [COLOR gray]{title}[/COLOR]'
            plot = f"[B]{title}[/B]\n{times}\n\n{item.get('description') or item.get('lead') or ''}"
        logo = os.path.join(images, f'{channel_id}.png')
        list_item = xbmcgui.ListItem(label=label)
        list_item.setArt({'thumb': logo, 'icon': logo})
        info = list_item.getVideoInfoTag()
        info.setMediaType('video')
        info.setTitle(label)
        info.setPlot(plot)
        list_item.setProperty('IsPlayable', 'true')
        xbmcplugin.addDirectoryItem(HANDLE, f"{BASE_URL}?{urlencode({'play': channel_id})}", list_item, False)
    xbmcplugin.setContent(HANDLE, 'videos')
    xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)


def stream_url(channel_id):
    data = call_api(f'{channel_id}/videos/playlist', {'videoType': 'LIVE'}, timeout=20)
    url = data['sources']['HLS'][0]['src']
    return 'https:' + url if url.startswith('//') else url


def fail(message):
    xbmcgui.Dialog().notification(ADDON.getAddonInfo('name'), message, xbmcgui.NOTIFICATION_ERROR, 6000)
    xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())


def play(channel_id):
    try:
        url = stream_url(channel_id)
    except HTTPError as error:
        body = error.read(500).decode('utf-8', 'replace')
        log(f'Kanál {channel_id}: HTTP {error.code} {body}', xbmc.LOGERROR)
        fail('Kanál je mimo Poľska blokovaný' if 'GEOIP' in body else f'TVP vrátilo chybu {error.code}')
        return
    except Exception as error:
        log(f'Kanál {channel_id}: {error!r}', xbmc.LOGERROR)
        fail('Stream sa nepodarilo získať')
        return
    proxy = xbmcgui.Window(10000).getProperty('plugin.video.tvpzive.proxy')
    if proxy:  # opravuje časovanie titulkov, pozri service.py
        url = f"{proxy}/master.m3u8?{urlencode({'u': url})}"
    list_item = xbmcgui.ListItem(path=url)
    list_item.setProperty('inputstream', 'inputstream.adaptive')
    list_item.setMimeType('application/vnd.apple.mpegurl')
    list_item.setContentLookup(False)
    xbmcplugin.setResolvedUrl(HANDLE, True, list_item)


if __name__ == '__main__':
    params = dict(parse_qsl(sys.argv[2].lstrip('?')))
    if 'play' in params:
        play(int(params['play']))
    else:
        list_channels()
