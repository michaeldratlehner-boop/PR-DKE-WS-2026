"""Lokale Messung über die zwei bestehenden HTTP-Endpunkte. Ohne --live keine API."""
import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path
from urllib.request import Request, urlopen
from datetime import datetime, timezone

from kennzahlen import retrieval_kennzahlen
from pruefe_dataset import pruefen

ORDNER = Path(__file__).resolve().parent
ROOT = ORDNER.parent
DATEI = ORDNER / 'golden_dataset.v1.2.json'


def anfrage(f):
    if f['bereich'] == 'berater':
        return {'frage': f['frage'], 'produkt_id': f['kontext']['produkt_id']}
    return f['eingabefilter']


def auswerten(f, antwort, trace):
    if f['bereich'] == 'produktfinder':
        ids = [p.get('produkt_id') for p in antwort['treffer']]
        soll = [q['produkt_id'] for q in f['erwartete_quellen']]
        if antwort.get('meldung'):
            return {'pruefen': 'Dienstmeldung – kein automatischer Erfolg'}
        return {'quelle_und_ids_passend': antwort['quelle'] == f['erwartete_datenquelle']
                and len(ids) == len(soll) and set(ids) == set(soll)}
    if not trace:
        return {'pruefen': 'Backend-Trace fehlt'}
    if not f['erwartete_quellen']:
        return {}
    def key(q):
        return q['dokument_id'], q['seite']
    soll = list(map(key, f['erwartete_quellen']))
    alternativ = set(map(key, f.get('alternative_quellen', [])))
    ist = [key(t) for t in trace['retrieval_treffer']]
    # Alternative Belege für denselben Sachverhalt zählen nur einmal (G-06).
    return retrieval_kennzahlen(soll, [soll[0] if k in alternativ else k for k in ist], k=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    gruppe = parser.add_mutually_exclusive_group()
    gruppe.add_argument('--fall', help='Ein Probelauf, z.B. G-01')
    gruppe.add_argument('--alle', action='store_true', help='Drei getrennte Runden')
    args = parser.parse_args()
    d = json.loads(DATEI.read_text(encoding='utf-8'))
    fehler = pruefen(d, final=True)
    if fehler:
        parser.error(str(fehler))
    faelle = [f for f in d['faelle'] if not args.fall or f['id'] == args.fall]
    if not faelle or (args.live and not (args.fall or args.alle)):
        parser.error('Gültige --fall ID oder --alle angeben.')
    if not args.live:
        for f in faelle:
            print(f['id'], f['endpunkt'], anfrage(f))
        print('Vorschau, keine API-Aufrufe.')
        return
    base = 'http://127.0.0.1:8000'
    with urlopen(base + '/health', timeout=5) as r:
        if json.load(r).get('status') != 'ok':
            parser.error('Backend nicht bereit.')
    commit = subprocess.run(['git','rev-parse','HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    ziel = ROOT / 'traces' / ('messung_' + datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f'))
    ziel.mkdir(parents=True)
    print(ziel)
    for runde in range(1, 4 if args.alle else 2):
        for f in faelle:
            body = anfrage(f)
            url = base + f['endpunkt'].split()[1]
            req = Request(url, json.dumps(body).encode(), {'Content-Type':'application/json'})
            lauf = dict(fall_id=f['id'], durchlauf=runde, pilot=bool(args.fall), code=commit or None,
                        zeit_utc=datetime.now(timezone.utc).isoformat(), referenzstand=d['datenstand'],
                        dataset_sha256=hashlib.sha256(DATEI.read_bytes()).hexdigest(),
                        endpunkt=f['endpunkt'], eingabe=body, status='offen')
            start = time.perf_counter()
            try:
                with urlopen(req, timeout=90) as r:
                    a = json.load(r)
                    lauf.update(http=r.status, ausgabe=a, trace_id=a.get('trace_id'),
                                http_ms=round((time.perf_counter()-start)*1000,2))
                trace = None
                if f['bereich']=='berater' and a.get('trace_id'):
                    datei = ROOT / 'traces' / (a['trace_id']+'.jsonl')
                    if datei.is_file():
                        trace = json.loads(datei.read_text(encoding='utf-8').strip())
                        if trace['trace_id'] != a['trace_id']:
                            raise ValueError('Trace-ID')
                        lauf['backend_trace'] = trace
                werte = auswerten(f,a,trace)
                lauf.update(werte, status='prüfen' if 'pruefen' in werte else 'erfasst')
            except Exception as exc:
                lauf.update(status='technischer Fehler', fehler=type(exc).__name__, http=getattr(exc,'code',lauf.get('http')))
            name = f"{f['id']}_{runde}"
            (ziel/(name+'.json')).write_text(json.dumps(lauf,ensure_ascii=False,indent=2),encoding='utf-8')
            print(name, lauf['status'], lauf.get('pruefen',''),flush=True)
            if lauf['status']=='technischer Fehler':
                raise SystemExit('Abbruch. Bisherige Daten bleiben gespeichert. Backend prüfen.')
            time.sleep(0.3)


if __name__ == '__main__':
    main()
