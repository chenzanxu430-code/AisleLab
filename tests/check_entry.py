"""Read-only contest artifact check. Python 3.10+, standard library only."""
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree
from hashlib import sha256
import json, csv, sys, difflib, tempfile, re
R=Path(__file__).resolve().parents[1]
E=R/'evidence'
sys.dont_write_bytecode=True
sys.path.insert(0,str(R/'demo'))
import build_replay

def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def read(path):
    return path.read_text(encoding='utf-8-sig')

def main():
    lines=read(R/'SHA256SUMS.txt').splitlines()
    for line in lines:
        key, name=line.split('  ',1)
        path=R/name
        check(path.resolve().is_relative_to(R) and path.is_file(),name)
        check(sha256(path.read_bytes()).hexdigest()==key, 'Changed artifact '+name)
    print('Verified',len(lines),'archived files')
    before=read(E/'audit-before.txt')
    current=read(R/'native/audit261.m')
    check(before.count("'Fixed34'}")==2 and before.replace("'Fixed34'}","'Fixed34','Fixed35'}")==current,'Unexpected audit change')
    print('\n'.join(difflib.unified_diff(before.splitlines(), current.splitlines(), 'before', 'after', n=0, lineterm='')))
    report=json.loads(read(E/'validation35.json'))
    check(len(report)==4 and len({r['model'] for r in report})==4, 'Need four distinct models')
    for r in report:
        with ZipFile(R/(r['model']+'.slx')) as z:
            check(z.testzip() is None,'Damaged SLX')
            root=ElementTree.fromstring(z.read('simulink/systems/system_root.xml'))
        blocks={e.get('SID'): e.get('Name') for e in root.findall('Block')}
        edges=set()
        for edge in root.findall('Line'):
            src=edge.findtext("P[@Name='Src']").split('#')[0]
            for dst in edge.iter('P'):
                if dst.get('Name')=='Dst':
                    edges.add((blocks[src],blocks[dst.text.split('#')[0]]))
        path=['Fleet state','Dock measurements','Dispatch policy','Observation and command','Warehouse plant','Fleet state']
        check(set(zip(path,path[1:])).issubset(edges), 'Broken feedback loop')
        check(r['states']==1481 and r['actions']==521 and r['indicators']==11,'Unexpected dimensions')
    page=read(R/'demo/Replay.html')
    s=page.split('<script type="application/json" id="records">',1)[1].split('</script>',1)[0]
    with tempfile.TemporaryDirectory() as tmp:
        for seed,pair in json.loads(s).items():
            check(seed in ('974230','974958'),'Unknown seed')
            for method,trace in pair.items():
                check(method in ('Neural35','Fixed35'),'Unknown method')
                (Path(tmp)/f'{seed}_{method}.json').write_text(json.dumps(trace),encoding='utf8')
        traces=build_replay.load_cases(Path(tmp),E)
    check(sum(len(v['ticks']) for p in traces.values() for v in p.values())==1048,'Sample count')
    with (R/'benchmark/paired.csv').open(encoding='utf-8-sig') as fs:
        rows=[r for r in csv.DictReader(fs) if r['fleet']=='128' and r['scope']=='all' and r['reference']=='Neural35']
    for method,counts in [('Four35',(42792,3583,595)),('Fixed35',(42792,2935,0))]:
        group=[r for r in rows if r['model']==method]
        totals=tuple(sum(int(r[k]) for r in group) for k in ['runs','p95_wins','p95_win_p99_loss'])
        check(len(group)==2 and totals==counts,'Invalid denominator for '+method)
    print('PASS. Four SLX structures, 1,048 samples, six changed delivery times, two review denominators.')
    print('Offline evidence check only. Use validate_entry35 in Simulink to run the models.')

if __name__=='__main__':
    main()
