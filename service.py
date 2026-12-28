# -*- coding: utf-8 -*-
"""Lokálne proxy pre titulky TVP.

Video má v fMP4 celý čas (dnes ~1,76 mil. s), WebVTT len 33-bitový MPEGTS čas, ktorý
každých ~26,5 h pretečie. Kodi pretečenia nepripočíta a titulky nikdy nezobrazí, preto ich
tu dopĺňame. Obraz a zvuk idú priamo z CDN, cez proxy tečú len playlisty a titulky.
"""
import re
import secrets
import struct
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

import xbmc
import xbmcgui

PROPERTY = 'plugin.video.tvpzive.proxy'
WRAP = 1 << 33
CLOCK = 90000
READ_AHEAD = 48
CACHE_SIZE = 1500


def log(message, level=xbmc.LOGINFO):
    xbmc.log(f'[plugin.video.tvpzive] {message}', level)


def fetch(url):
    """Vráti (konečná adresa po presmerovaní, obsah)."""
    with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=10) as response:
        return response.geturl(), response.read()


def segment_uris(playlist):
    return [line for line in playlist.splitlines() if line and not line.startswith('#')]


def find_box(data, *path):
    start, end = 0, len(data)
    for name in path:
        while start + 8 <= end:
            size, kind = struct.unpack('>I4s', data[start:start + 8])
            if size < 8:
                raise ValueError('neplatný MP4 box')
            if kind == name:
                start, end = start + 8, start + size
                break
            start += size
        else:
            raise ValueError(f'chýba MP4 box {name}')
    return data[start:end]


def clock_offset(playlist_url):
    """Rozdiel medzi časom streamu a systémovým časom v sekundách."""
    base, body = fetch(playlist_url)
    playlist = body.decode('utf-8')
    init = re.search(r'#EXT-X-MAP:.*?URI="([^"]+)"', playlist)
    mdhd = find_box(fetch(urljoin(base, init[1]))[1], b'moov', b'trak', b'mdia', b'mdhd')
    timescale = struct.unpack('>I', mdhd[20:24] if mdhd[0] else mdhd[12:16])[0]
    segment = fetch(urljoin(base, segment_uris(playlist)[-1]))[1]
    tfdt = find_box(segment, b'moof', b'traf', b'tfdt')
    ticks = struct.unpack('>Q', tfdt[4:12])[0] if tfdt[0] else struct.unpack('>I', tfdt[4:8])[0]
    return ticks / timescale - time.time()


def unwrap(body, offset):
    """Doplní do X-TIMESTAMP-MAP počet pretečení podľa očakávaného času streamu."""
    expected = (time.time() + offset) * CLOCK

    def replace(match):
        ticks = int(match[2])
        return match[1] + str(ticks + max(0, round((expected - ticks) / WRAP)) * WRAP).encode()
    return re.sub(rb'(X-TIMESTAMP-MAP=[^\n]*?MPEGTS:)(\d+)', replace, body, count=1)


class Subtitles:
    """Stiahnuté segmenty titulkov s paralelným načítaním dopredu.

    Po znovuotvorení titulkov ich inputstream.adaptive číta od začiatku 30 min okna po jednom
    a obraz zatiaľ stojí; bez načítania dopredu to trvá ~45 s.
    """

    def __init__(self):
        self.lock = threading.Lock()
        self.pool = ThreadPoolExecutor(8)
        self.cache = OrderedDict()
        self.order = []
        self.index = {}

    def set_playlist(self, urls):
        with self.lock:
            self.order = urls
            self.index = {url: i for i, url in enumerate(urls)}

    def _submit(self, url):
        future = self.cache.get(url)
        if future is None or (future.done() and future.exception()):
            future = self.cache[url] = self.pool.submit(lambda: fetch(url)[1])
            while len(self.cache) > CACHE_SIZE:
                self.cache.popitem(last=False)
        return future

    def get(self, url):
        with self.lock:
            future = self._submit(url)
            position = self.index.get(url)
            if position is not None:
                for following in self.order[position + 1:position + 1 + READ_AHEAD]:
                    self._submit(following)
        return future.result(timeout=15)


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *args):
        pass

    def link(self, action, **params):
        return f'{self.server.address}/{action}?{urlencode(params)}'

    def master(self, url, _offset):
        base, body = fetch(url)
        lines, audio = body.decode('utf-8').splitlines(), None
        for line in lines:
            if 'TYPE=AUDIO' in line and 'URI="' in line:
                audio = urljoin(base, re.search(r'URI="([^"]+)"', line)[1])
                break
        try:
            offset = clock_offset(audio or urljoin(base, segment_uris('\n'.join(lines))[0]))
        except Exception as error:
            log(f'Čas streamu sa nepodarilo zistiť, titulky nemusia fungovať: {error!r}', xbmc.LOGWARNING)
            offset = ''
        out = []
        for line in lines:
            if line.startswith('#'):
                def replace(match, subtitles='TYPE=SUBTITLES' in line):
                    target = urljoin(base, match[1])
                    return f'URI="{self.link("subs.m3u8", u=target, o=offset) if subtitles else target}"'
                line = re.sub(r'URI="([^"]+)"', replace, line)
                if 'TYPE=SUBTITLES' in line:
                    # Inak Kodi stopu po otvorení vypne a „zobraziť titulky“ ju už nezapne.
                    line = re.sub(r'\b(DEFAULT|AUTOSELECT)=NO\b', r'\1=YES', line)
            elif line:
                line = urljoin(base, line)
            out.append(line)
        return 'application/vnd.apple.mpegurl', '\n'.join(out).encode() + b'\n'

    def subs(self, url, offset):
        base, body = fetch(url)
        playlist = body.decode('utf-8')
        self.server.subtitles.set_playlist([urljoin(base, uri) for uri in segment_uris(playlist)])
        out = [self.link('segment.vtt', u=urljoin(base, line), o=offset)
               if line and not line.startswith('#') else line for line in playlist.splitlines()]
        return 'application/vnd.apple.mpegurl', '\n'.join(out).encode() + b'\n'

    def segment(self, url, offset):
        body = self.server.subtitles.get(url)
        return 'text/vtt', unwrap(body, float(offset)) if offset else body

    def do_GET(self):
        parts = urlsplit(self.path)
        _, token, action = (parts.path.split('/', 2) + ['', ''])[:3]
        handler = {'master.m3u8': self.master, 'subs.m3u8': self.subs, 'segment.vtt': self.segment}.get(action)
        params = parse_qs(parts.query)
        url = params.get('u', [''])[0]
        if token != self.server.token or not handler or not url.startswith('https://'):
            self.send_error(404)
            return
        try:
            mime, body = handler(url, params.get('o', [''])[0])
        except Exception as error:
            log(f'Proxy {action}: {error!r}', xbmc.LOGERROR)
            self.send_error(502)
            return
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start_server():
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    server.token = secrets.token_urlsafe(12)
    server.address = f'http://127.0.0.1:{server.server_port}/{server.token}'
    server.subtitles = Subtitles()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == '__main__':
    proxy = start_server()
    window = xbmcgui.Window(10000)
    window.setProperty(PROPERTY, proxy.address)
    log('Proxy titulkov beží')
    xbmc.Monitor().waitForAbort()
    window.clearProperty(PROPERTY)
    proxy.shutdown()
    proxy.server_close()
    proxy.subtitles.pool.shutdown(wait=False, cancel_futures=True)
