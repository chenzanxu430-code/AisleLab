"""Independent fixed-cutoff sensitivity study on a systematic sample.

The selected keys do not depend on outcomes. --run needs g++ and OpenMP.
Without --run, recompute all summaries and match both original policies.
"""
import argparse
import csv
import gzip
import lzma
import math
import sys
import tempfile
import subprocess
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from statistics import fmean

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE.parent))
import run39

CUTS=(-1,0,10,20,30,40,50,60,80,100)
COLUMNS="seed layout pulse ticks finish vehicleJ facilityJ rush p95 p99 maximum pre95 pre99 premax".split()


def keys():
    with (ROOT/'data/windows35.csv').open(encoding='utf-8-sig') as f:
        for x in list(csv.DictReader(f))[::5]:
            seed,day=int(x['seed']),int(x['day'])
            if seed in (974517,974189,973785,974507,972725):
                continue
            for layout in range(1,9):
                if day<=120 and layout<=5:
                    continue
                for p in range(1+int(int(x['changed'])>0)):
                    yield (seed,layout,p),day


def measure(path,workers):
    if path.exists():
        raise ValueError('Choose an unused archive path.')
    with tempfile.TemporaryDirectory() as stage:
        d=Path(stage)
        # Reuse the exact checked adapter. Change one constant to a per-run
        # member and let each selected threshold run a separate closed loop.
        exe=run39.compile39(d,SimpleNamespace(cxx='g++',serial=False))
        header=(HERE.parent/'protection39.hpp').read_text('utf8')
        marker='static constexpr int T=50, C='
        assert header.count(marker)==1
        (d/'protection39.hpp').write_text(header.replace(marker,'int T=50; static constexpr int C='),encoding='utf8')
        main=(HERE.parent/'engine39.cpp').read_text('utf8').split('    int rounds=stoi(argv[4]);')[0]
        main+=r"""
    ofstream output(argv[3]);
    vector<string> result(jobs.size());
    #pragma omp parallel for schedule(dynamic, 2) num_threads(stoi(argv[4]))
    for(int i=0;i<int(jobs.size());i++){
        auto &j=jobs[i];
        ostringstream row;
        row<<setprecision(16);
        for(int t: {CUT_LIST}){
            Policy p(j,Main37);
            p.runReviews=false;
            p.rule.guard=p.rule.fixed=p.rule.route=p.tune.on=true;
            p.tune.fixed=t>=0;
            if(t>=0)p.tune.T=t;
            auto output=p.execute(); auto &s=output.end;
            auto a=p.score(s);int wait[J],n=0;
            for(int k=0;k<J;k++)if(!p.D[k].rush)wait[n++]=s.start39[k]-p.D[k].release;
            sort(wait,wait+n);
            row<<j.seed<<','<<j.layout<<','<<j.stress<<','<<t<<','<<s.finish<<','<<s.veh<<','<<s.fac
               <<','<<a.rush<<','<<a.p95<<','<<a.p99<<','<<a.maximum<<','<<wait[(95*n+99)/100-1]
               <<','<<wait[(99*n+99)/100-1]<<','<<wait[n-1]<<'\n';
        }
        result[i]=row.str();
    }
    for(const auto& row:result)output<<row;
    return output ? 0 : 1;
}
""".replace('CUT_LIST',','.join(map(str,CUTS)))
        (d/'sweep.cpp').write_text(main,encoding='utf8')
        subprocess.run(['g++','-O3','-ffp-contract=off','-std=c++17','-fopenmp','-I',str(ROOT/'v38'),
                        str(d/'sweep.cpp'),'-o',str(exe)],check=True)
        with (d/'input').open('w') as f:
            print(run39.parameters()[128,'Fixed35'],file=f)
            for (s,l,p),day in keys():
                print(s,128,l,p,file=f)
        subprocess.run([str(exe),str(ROOT),str(d/'input'),str(d/'rows'),str(workers)],check=True)
        with (d/'table.csv').open('w',encoding='ascii',newline='') as f:
            f.write(','.join(COLUMNS)+'\n')
            f.write((d/'rows').read_text('ascii'))
        run39.pack(d/'table.csv',path)


def check(path):
    idx=dict(keys())
    controls={}
    with lzma.open(HERE.parent/'episodes39.csv.xz','rt',encoding='ascii') as f:
        for r in csv.DictReader(f):
            key=tuple(int(r[k]) for k in COLUMNS[:3])
            if key in idx:
                for t,c in ((50,'c'),(-1,'v')):
                    controls[key,t]=[float(r[c+'_'+field]) for field in COLUMNS[4:]]
    sums=defaultdict(list)
    with gzip.open(path,'rt',encoding='ascii') as f:
        data=csv.reader(f)
        assert next(data)==COLUMNS
        for key,day in idx.items():
            for t in CUTS:
                row=next(data)
                assert tuple(map(int,row[:4]))==key+(t,)
                vals=list(map(float,row[4:]))
                if (key,t) in controls:
                    assert vals==controls[key,t], (key,t)
                a,b,c,r,u,v,m,w,x,y=vals
                assert 0<w<=x<=y<=a and 0<u<=v<=m<=a and b>0 and c>0 and 0<r<=a
                sums[key[2],t,day].append((19200/a,(b/.9+c)/(3600*192),2*r,2*u,2*v,2*m,2*w,2*x,2*y))
        assert next(data,None) is None and len(controls)==2*len(idx)
    out=['pattern,threshold_s,scenarios,dates,throughput,wh_per_order,urgent_s,p95_s,p99_s,max_s,pre95_s,pre99_s,premax_s']
    for p,label in enumerate(('Natural','Burst')):
        for t in CUTS:
            selected=[rows for (pulse,cut,day),rows in sums.items() if pulse==p and cut==t]
            daily=[list(map(fmean,zip(*rows))) for rows in selected]
            vals=list(map(fmean,zip(*daily)))
            fields=[label,'adaptive' if t<0 else str(2*t),str(sum(map(len,selected))),str(len(daily))]
            out.append(','.join(fields+['%.6f'%v for v in vals]))
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    if not __debug__: raise RuntimeError('Please run with assertions enabled.')
    parser=argparse.ArgumentParser()
    parser.add_argument('--run',type=Path)
    parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    archive=HERE/'cutoffs39.csv.gz'
    if args.run:
        measure(args.run,args.workers)
        archive=args.run
    result=check(archive)
    published=HERE/'cutoffs39.csv'
    if args.write:
        published.write_text(result,encoding='ascii',newline='\n')
    else:
        assert published.read_text('ascii')==result
    print('PASS',len(dict(keys())),'scenario keys, ten cutoff treatments, both anchor columns verified.')
