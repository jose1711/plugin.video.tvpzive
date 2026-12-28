# -*- coding: utf-8 -*-
"""TVP na żywo: kanály, ktoré vod.tvp.pl vysiela aj mimo Poľska."""
import os
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode

import xbmc
import xbmcgui
import xbmcplugin

from resources.lib.api import CHANNELS, current_programmes, stream_url
from resources.lib.common import ADDON, PROXY_PROPERTY, log

# ID textov v resources/language
STR_GEOBLOCKED = 30001
STR_HTTP_ERROR = 30002
STR_NO_STREAM = 30003


def list_channels(base_url, handle):
    programmes = current_programmes()
    media = os.path.join(ADDON.getAddonInfo('path'), 'resources', 'media')
    for channel_id, name in CHANNELS:
        label, plot = name, ''
        if channel_id in programmes:
            item, since, till = programmes[channel_id]
            title = item.get('title') or ''
            times = f'{since.astimezone():%H:%M} – {till.astimezone():%H:%M}'
            label = f'{name}  [COLOR gray]{title}[/COLOR]'
            plot = f"[B]{title}[/B]\n{times}\n\n{item.get('description') or item.get('lead') or ''}"
        logo = os.path.join(media, f'{channel_id}.png')
        list_item = xbmcgui.ListItem(label=label)
        list_item.setArt({'thumb': logo, 'icon': logo})
        info = list_item.getVideoInfoTag()
        info.setMediaType('video')
        info.setTitle(label)
        info.setPlot(plot)
        list_item.setProperty('IsPlayable', 'true')
        xbmcplugin.addDirectoryItem(handle, f"{base_url}?{urlencode({'play': channel_id})}", list_item, False)
    xbmcplugin.setContent(handle, 'videos')
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)


def fail(handle, message):
    xbmcgui.Dialog().notification(ADDON.getAddonInfo('name'), message, xbmcgui.NOTIFICATION_ERROR, 6000)
    xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())


def play(handle, channel_id):
    try:
        url = stream_url(channel_id)
    except HTTPError as error:
        body = error.read(500).decode('utf-8', 'replace')
        log(f'Channel {channel_id}: HTTP {error.code} {body}', xbmc.LOGERROR)
        if 'GEOIP' in body:
            fail(handle, ADDON.getLocalizedString(STR_GEOBLOCKED))
        else:
            fail(handle, ADDON.getLocalizedString(STR_HTTP_ERROR).format(code=error.code))
        return
    except Exception as error:
        log(f'Channel {channel_id}: {error!r}', xbmc.LOGERROR)
        fail(handle, ADDON.getLocalizedString(STR_NO_STREAM))
        return
    proxy = xbmcgui.Window(10000).getProperty(PROXY_PROPERTY)
    if proxy:  # opravuje časovanie titulkov, pozri proxy.py
        url = f"{proxy}/master.m3u8?{urlencode({'u': url})}"
    list_item = xbmcgui.ListItem(path=url)
    list_item.setProperty('inputstream', 'inputstream.adaptive')
    list_item.setMimeType('application/vnd.apple.mpegurl')
    list_item.setContentLookup(False)
    xbmcplugin.setResolvedUrl(handle, True, list_item)


def run(argv):
    base_url, handle = argv[0], int(argv[1])
    params = dict(parse_qsl(argv[2].lstrip('?')))
    if 'play' in params:
        play(handle, int(params['play']))
    else:
        list_channels(base_url, handle)
