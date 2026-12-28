# -*- coding: utf-8 -*-
"""Spoločné pomôcky pre doplnok aj službu."""
from urllib.request import Request, urlopen

import xbmc
import xbmcaddon

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo('id')
PROXY_PROPERTY = f'{ADDON_ID}.proxy'  # vlastnosť okna 10000 s adresou proxy
USER_AGENT = 'Mozilla/5.0'  # CDN odmieta predvolený Python-urllib


def log(message, level=xbmc.LOGINFO):
    xbmc.log(f'[{ADDON_ID}] {message}', level)


def fetch(url, timeout=10):
    """Vráti (konečná adresa po presmerovaní, obsah)."""
    with urlopen(Request(url, headers={'User-Agent': USER_AGENT}), timeout=timeout) as response:
        return response.geturl(), response.read()
