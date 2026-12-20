#!/usr/bin/env python3
"""Пощальонът: събира заетите дати от приложението (телефон/Viber) и от сайта (собствените му резервации и
затворени дни) и ги публикува като един календар само със „Заето“ — за Booking, който не приема линкове от хостинга.
Ако някой източник не отговори правилно, НЕ пише нищо (иначе Booking би отворил датите)."""
import hashlib, os, re, sys, time, urllib.request, datetime

IZTOCHNICI = {'prilozhenie': os.environ.get('MZ_APP_ICAL', ''), 'sait': os.environ.get('MZ_SAIT_ICAL', '')}
IZHOD = os.environ.get('MZ_IZHOD', 'kalendar.ics')

def vzemi1(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mezinska-Poshtalyon/1.0', 'Cache-Control': 'no-cache'})
    with urllib.request.urlopen(req, timeout=30) as r:
        kod, vid = r.status, r.headers.get('Content-Type', '')
        t = r.read().decode('utf-8', 'replace')
    if 'BEGIN:VCALENDAR' not in t or 'END:VCALENDAR' not in t:
        nachalo = re.sub(r'\s+', ' ', t[:160])
        raise ValueError(f'не е календар (HTTP {kod}, {vid or "без вид"}, {len(t)} знака: «{nachalo}»)')
    return t

def vzemi(url, opiti=3):
    """Хостингът понякога връща празно/друго за миг → до 3 опита през 20 с, преди да се откажем."""
    for i in range(1, opiti + 1):
        try: return vzemi1(url)
        except Exception as ex:
            print(f'  опит {i}: {ex}', flush=True)
            if i == opiti: raise
            time.sleep(20)

def sabitiya(txt):
    txt = re.sub(r'\r?\n[ \t]', '', txt.replace('\r\n', '\n'))
    ev, out = None, []
    for line in txt.split('\n'):
        if line == 'BEGIN:VEVENT': ev = {}; continue
        if line == 'END:VEVENT':
            if ev and ev.get('DTSTART') and ev.get('DTEND'): out.append(ev)
            ev = None; continue
        if ev is None or ':' not in line: continue
        k, v = line.split(':', 1); k = k.split(';')[0].upper()
        if k in ('DTSTART', 'DTEND'): v = re.sub(r'\D', '', v)[:8]
        if k in ('DTSTART', 'DTEND', 'SUMMARY'): ev[k] = v
    return out

def nashe(iz, e):
    """Сайтът изнася и копия от Airbnb/Booking — те НЕ се пращат обратно (Booking ги има)."""
    if iz == 'prilozhenie': return True
    s = e.get('SUMMARY', '')
    if re.match(r'^BLOCKED', s, re.I): return True                        # затворено в сайта
    if re.match(r'^(Reserved|CLOSED|.*Not available)', s, re.I): return False  # копия
    return True                                                           # „Име (номер)“ = резервация от сайта

def main():
    dnes = datetime.date.today().strftime('%Y%m%d')
    periodi = set()
    for iz, url in IZTOCHNICI.items():
        if not url: sys.exit(f'липсва линк: {iz}')
        try: txt = vzemi(url)
        except Exception as ex: sys.exit(f'{iz}: {ex} — календарът НЕ е обновен')
        for e in sabitiya(txt):
            if e['DTEND'] >= dnes and nashe(iz, e): periodi.add((e['DTSTART'], e['DTEND']))
    redove = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Spa Villa Mezinska//Poshtalyon//BG', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH']
    for a, d in sorted(periodi):
        uid = hashlib.sha1(f'{a}-{d}'.encode()).hexdigest()[:20]
        redove += ['BEGIN:VEVENT', f'UID:{uid}@mezinska-poshtalyon', f'DTSTAMP:{a}T000000Z', f'DTSTART;VALUE=DATE:{a}',
                   f'DTEND;VALUE=DATE:{d}', 'SUMMARY:Not available', 'END:VEVENT']
    # Booking не приема празен календар → едно безобидно събитие в миналото
    redove += ['BEGIN:VEVENT', 'UID:pazach-2020@mezinska-poshtalyon', 'DTSTAMP:20200101T000000Z', 'DTSTART;VALUE=DATE:20200101',
               'DTEND;VALUE=DATE:20200102', 'SUMMARY:Not available', 'END:VEVENT']
    redove.append('END:VCALENDAR')
    novo = '\r\n'.join(redove) + '\r\n'
    staro = open(IZHOD, encoding='utf-8', newline='').read() if os.path.exists(IZHOD) else ''
    if novo != staro:
        open(IZHOD, 'w', encoding='utf-8', newline='').write(novo)
    print(f'{len(periodi)} периода; {"променен" if novo != staro else "без промяна"}')

if __name__ == '__main__':
    main()
