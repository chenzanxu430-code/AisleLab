"""Cross-check the evaluation maxima in post-freeze native traces.
Optional positional arguments: an alternate native CSV and a full C++ exit ledger.
"""
import csv
import hashlib
import lzma
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
POLICIES = dict(zip("Carry36 Main37 Main38 Fixed38 NoPool39 NoMatch39 Fixed39 NoRoute39 Main39".split(),
                    "gmhpabcdv", strict=True))


def check(path, ledger=None):
    def table(p):
        with p.open(encoding='utf-8-sig',newline='') as f:
            yield from csv.DictReader(f)

    peaks = [r for r in table(HERE/'orders39.csv') if r['scope']=='test' and r['model']=='Main39']
    assert len(peaks)==8
    keys = {(int(r['peak_seed']),int(r['peak_layout']),int(r['pulse']),int(r['peak_line'])) for r in peaks}
    assert len(keys)==5
    pending = {key[:3] for key in keys}
    grid = {}
    with lzma.open(HERE.parent/'episodes39.csv.xz','rt',encoding='ascii') as f:
        cols=next(f).strip().split(',')
        for line in f:
            s,n,l,b,rest=line.split(',',4)
            key=int(s),int(l),int(b)
            if key in pending:
                assert n=='128' and key not in grid
                grid[key]=dict(zip(cols[4:],map(float,rest.split(',')),strict=True))
    assert set(grid)==pending

    traces={}
    for r in table(path):
        method=r.pop('method')
        d={k:int(v) for k,v in r.items()}
        key=d['seed'],d['layout'],d['pulse'],d['order']
        assert key in keys and (key,method) not in traces
        traces[key,method]=d
        code=POLICIES[method]
        g=grid[key[:3]]
        assert d['ordinaryMaxWait']==g[code+'_premax'] and d['lastExit']==g[code+'_finish']
        assert 0<=d['assigned']-d['release']<=d['ordinaryMaxWait']
        assert d['assigned']%2==0 and d['urgent']==0 and 1<=d['robot']<=128
        assert d['assigned']<d['pickup']<d['qc']<=d['admitQC']<d['pack']<=d['admitPack']<d['belt']
        assert d['admitPack']+11<=d['belt']==d['exit']-8 and d['exit']<=d['lastExit']
        assert 0<=d['shortMatch']<=d['inPool']<=d['opportunities']
        assert d['release']<=d['firstInPool']<=d['assigned']
        assert (d['firstShortMatch']==-1)==(d['shortMatch']==0)
        if d['shortMatch']:
            assert d['firstInPool']<=d['firstShortMatch']<=d['assigned']
        if d['firstCredit']!=-1:
            assert code in 'abcdv' and d['release']<=d['firstCredit']<=d['assigned']
    assert len(traces)==len(keys)*len(POLICIES)
    for r in peaks:
        k=int(r['peak_seed']),int(r['peak_layout']),int(r['pulse']),int(r['peak_line'])
        ref=r['reference']
        gap=traces[k,'Main39']['exit']-traces[k,ref]['exit']
        stem='v_'+POLICIES[ref]+'_'
        assert gap==grid[k[:3]][stem+'worst'] and k[-1]==grid[k[:3]][stem+'worstID']
        assert 2*gap==int(r['worst_s'])
    if ledger:
        found=set()
        for r in table(ledger):
            k=tuple(int(r[x]) for x in ('seed','layout','pulse','id'))
            if k not in keys:
                continue
            assert k not in found
            found.add(k)
            for name,p in POLICIES.items():
                d=traces[k,name]
                assert (int(r[p]),int(r['release']),int(r['rush']))==(d['exit'],d['release'],d['urgent'])
        assert found==keys
    # Verify all remaining stage timestamps, including those absent from the grid.
    def digest(p):
        return hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    assert digest(path)==digest(HERE/'extremes39.csv')
    print('PASS 45 native rows, 8 paired maxima, 5 IDs, 4 scenarios.' +
          (' C++ individual exit clocks agree.' if ledger else ''))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled.')
    check(*([Path(s) for s in sys.argv[1:]] or [HERE/'extremes39.csv']))
