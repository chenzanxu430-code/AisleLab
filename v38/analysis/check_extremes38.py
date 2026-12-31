"""Locate residual extreme delays and reconcile the native examples."""
import csv
import gzip
from pathlib import Path
import argparse

HERE = Path(__file__).resolve().parent
V = HERE.parent
POLICY = dict(Carry36='g', Main37='m', NoGuard38='d', NoRoute38='r', Fixed38='p', Main38='h')


def peak_keys():
    with (V.parent/'data/windows35.csv').open(encoding='utf-8-sig') as file:
        idx = {int(r['seed']):r for r in csv.DictReader(file)}
    peaks = {}
    n = 0
    with gzip.open(V/'episodes38.csv.gz', 'rt', encoding='ascii') as file:
        for row in csv.DictReader(file):
            s, l, p = (int(row[k]) for k in ('seed','layout','pulse'))
            if s == 974517 or (int(idx[s]['day']) <= 120 and l <= 5) or (p and not int(idx[s]['changed'])):
                continue
            n += 1
            for ref in ('g','m'):
                k = 'h_' + ref + '_worst'
                mark = (2 * int(row[k]), s, l, int(row[k+'ID']))
                peaks[ref,p] = max(mark, peaks.get((ref,p), ()))
    assert n == 36531
    return peaks


def split(r):
    assert r['release'] <= r['tick'] < r['arrivePick'] <= r['arriveQC'] <= r['startQC']
    assert r['arrivePack'] >= r['startQC']+8 and r['startPack'] >= r['arrivePack']
    assert r['startBelt'] == r['startPack']+11 and r['delivered'] == r['startBelt']+8
    return (r['tick']-r['release'], r['arrivePack']-r['tick'], r['startPack']-r['arrivePack'])


def check(ledger=None):
    peaks = peak_keys()
    with (HERE/'extremes38.csv').open(encoding='ascii') as file:
        rows = {}
        for row in csv.DictReader(file):
            ref, policy = row.pop('reference'), row.pop('policy')
            r = {key:int(v) for key,v in row.items()}
            k = ref, r['pulse']
            target = peaks[k]
            assert target[1:] == (r['seed'],r['layout'],r['job'])
            assert (k,policy) not in rows and not r['urgent']
            split(r)
            rows[k,policy] = r
    assert len(rows) == 24
    for k, peak in sorted(peaks.items()):
        ctrl = 'Carry36' if k[0]=='g' else 'Main37'
        a,b = rows[k,ctrl], rows[k,'Main38']
        assert a['release'] == b['release']
        diffs = [2*(y-x) for x,y in zip(split(a),split(b))]
        assert sum(diffs) == 2*(b['delivered']-a['delivered']) == peak[0]
        print(ctrl, 'pulse', k[1], 'window', peak[1], 'order', peak[3], 'seconds', diffs, 'total', peak[0])
    if ledger:
        with ledger.open(encoding='ascii') as file:
            table = {(int(r['seed']),int(r['layout']),int(r['pulse']),int(r['id'])):r for r in csv.DictReader(file)}
        for (_,policy),r in rows.items():
            j = table[r['seed'],r['layout'],r['pulse'],r['job']]
            assert (int(j[POLICY[policy]]),int(j['release']),int(j['rush'])) == (r['delivered'],r['release'],r['urgent'])
        print('PASS. All 24 exits agree with the supplied C++ order ledger.')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O so assertions remain enabled.')
    parser = argparse.ArgumentParser()
    parser.add_argument('--ledger',type=Path)
    check(parser.parse_args().ledger)
