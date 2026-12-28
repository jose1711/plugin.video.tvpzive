# TVP na żywo

Kodi doplnok (Kodi 21, vyžaduje `inputstream.adaptive`) so živým vysielaním kanálov, ktoré
[vod.tvp.pl](https://vod.tvp.pl) sprístupňuje aj mimo Poľska: TVP Polonia, TVP Info a TVP World.
Netreba účet ani prihlásenie. Pri každom kanáli je názov a popis práve vysielanej relácie.

## Inštalácia

Stiahnite ZIP zo stránky [Releases](https://github.com/jose1711/plugin.video.tvpzive/releases)
a v Kodi zvoľte *Doplnky → Inštalovať zo súboru zip*. Doplnok sa sám neaktualizuje.

## Titulky

Časť relácií má poľské titulky. Doplnok ich zapína automaticky a opravuje ich časovanie, inak by ich
Kodi nezobrazilo: playlisty a titulky idú cez malé proxy na 127.0.0.1 (`resources/lib/proxy.py`), obraz a zvuk
priamo z TVP.

Známe obmedzenie: po ručnom výbere titulkovej stopy v menu prehrávača obraz na niekoľko sekúnd zastane.

## English

Kodi add-on for the live TVP channels available outside Poland (TVP Polonia, TVP Info, TVP World).
It also fixes the timing of the Polish subtitles, which Kodi would otherwise not display.

---

Neoficiálny doplnok, nie je spojený s Telewizja Polska S.A. Názvy a logá kanálov patria ich vlastníkovi.
Licencia: GPL-2.0-or-later.
