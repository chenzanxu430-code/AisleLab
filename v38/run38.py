"""Replay V38 with the archived plant. Python 3.10+ and a C++17 compiler."""
import argparse, csv, gzip, hashlib, os, subprocess, sys, tempfile, time
from pathlib import Path
from itertools import product

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'benchmark'))
sys.dont_write_bytecode=True
from episodes import windows, check_files, require
from replay import parameters

def prev_source():
    src=(ROOT/'benchmark/fast35.cpp').read_text('utf-8-sig')
    # The original loader refers to an extra training set. Use only holdout35.
    for old,new in [
        ('{"holdout32.csv","holdout35.csv"}','{"holdout35.csv"}'),
        ('struct Engine{','struct Engine{\n    int middle37=0;bool early37=false;'),
        ('                add[j]+=shift[j];','''                if(!o.rush){
                    int remaining=J-s.issued;
                    if(early37 && remaining>96)shift[j]-=120*M.complete[plane][slot]+180*best;
                    if(remaining<=96 && remaining>40)shift[j]+=middle37*M.complete[plane][slot];
                }
                add[j]+=shift[j];''')]:
        require(src.count(old)==1,'Header hook mismatch')
        src=src.replace(old,new)
    return src[:src.rfind('}')]+'    return 0;\n}\n'

def compile38(tmp,opt):
    # Reuse the exact V37 baseline adapter. The staged source has checked,
    # unique insertion points. The files in the legacy trees stay untouched.
    src=prev_source()
    def patch(src, before, after):
        require(src.count(before)==1,'Unexpected legacy code at '+before[:45])
        return src.replace(before,after)
    for before,after in (
        ('struct State{','struct State{\n    int line38[N]={};'),
        ('struct Engine{','#include "admission38.hpp"\nstruct Engine{\n    Protection38 rule;'),
        ('add[j]+=shift[j];','''if(rule.guard || rule.route)
                    shift[j]+=rule.adjust(o.rush,J-s.issued,t-o.release,count,best,M.complete[plane][slot]);
                add[j]+=shift[j];'''),
        ('bool Q[K]={},B[K]={};','Grants38 grant(rule.guard);\n        bool Q[K]={},B[K]={};'),
        ('if(r.p==5){assert(!Q[r.q]);','''if(rule.guard && (r.p==4||r.p==7)){
                auto &o=D[r.job];
                grant.bid(r.p==4?r.q:K+r.b,i,rule.priority(o.rush,t-o.release,s.line38[i]));
            }
            if(r.p==5){assert(!Q[r.q]);'''),
        ('if(r.p==4&&!Q[r.q])','if(r.p==4&&!Q[r.q]&&(!rule.guard||grant.chosen[r.q]==i))'),
        ('if(r.p==7&&!B[r.b])','if(r.p==7&&!B[r.b]&&(!rule.guard||grant.chosen[K+r.b]==i))'),
        ('s.wait+=wait;s.paused+=frozen;', '''if(rule.guard && r.p>=4 && r.p<=8)
                s.line38[i]=(r.p==4||r.p==7)?s.line38[i]+1:0;
            s.wait+=wait;s.paused+=frozen;''')):
        src=patch(src,before,after)
    (tmp/'reference.hpp').write_text(src,encoding='utf-8')
    policy=(ROOT/'v37/engine37.cpp').read_text('utf8').split('constexpr const char* fields=')[0]
    for before,after in (
        ('if (physical(a)!=physical(b)', 'if(!equal(a.line38,a.line38+n,b.line38))return false;\n    if (physical(a)!=physical(b)'),
        ('Mode mode;', 'Mode mode;\n    bool runReviews=true;'),
        ('bool check=!branch','bool check=runReviews && !branch'),
        ('if(urgent&&rushGuard){','if((urgent&&rushGuard)||(!urgent&&rule.route)){'),
        ('1000*M.f[o.slot][v]+M.proxy', '1000*M.f[o.slot][v]+(urgent?1:100)*M.proxy'),
        ('if(rushGuard)delay+=600*', 'if(rushGuard)delay+=(rule.route?70:600)*')):
        policy=patch(policy,before,after)
    (tmp/'policy.hpp').write_text(policy+'\n}\n',encoding='utf-8')
    exe=tmp/('engine38.exe' if os.name=='nt' else 'engine38')
    flags=['-std=c++17','-O3','-ffp-contract=off','-I',str(tmp),'-I',str(HERE)]
    if not opt.serial:flags.append('-fopenmp')
    subprocess.run([opt.cxx,*flags,str(HERE/'engine38.cpp'),'-o',str(exe)],check=True)
    return exe

def keyset(w,opt):
    ids=[row['seed'] for row in w]
    levels=range(1,9)
    if opt.full: pass
    elif opt.clock:ids=ids[::127]
    elif opt.pilot:
        ids=[r['seed'] for r in w if r['day']<=120][::18]
        levels=range(1,6)
    else:ids=sorted(set(opt.seeds or [974517,972037,972073]))
    return list(product(ids,[128],levels,(0,1)))

def pack(src,dest):
    with dest.open("xb") as io:
        with gzip.GzipFile(filename='',fileobj=io,mode='wb',mtime=0,compresslevel=6) as gz:
            with src.open('rb') as f:
                for line in f:gz.write(line.replace(b'\r\n',b'\n'))

def run(opt):
    start=time.monotonic()
    check_files()
    keys=keyset(windows(),opt)
    if opt.output:
        require(not opt.output.exists(),'Use a new output name')
    if opt.orders:
        require(not opt.orders.exists() and opt.orders!=opt.output,'Use a fresh order ledger filename')
    with tempfile.TemporaryDirectory(dir=opt.tmp) as tmp:
        tmp=Path(tmp)
        exe=compile38(tmp,opt)
        inp=tmp/'keys.txt'; stats=tmp/'table.csv'
        with inp.open('w',encoding='ascii') as f:
            print(parameters()[128,'Fixed35'],file=f)
            for k in keys:print(*k,file=f)
        print(len(keys),'paired scenarios, eight policies',flush=True)
        subprocess.run([str(exe),str(ROOT),str(inp),str(stats),'4' if opt.clock else '0']+([str(opt.orders)] if opt.orders else []),
            check=True,env={**os.environ,'OMP_NUM_THREADS':str(1 if opt.clock else opt.workers)})
        archive=HERE/'episodes38.csv.gz'
        with stats.open('r',encoding='ascii',newline='') as f:
            counter=0
            for k,r in zip(keys,csv.DictReader(f),strict=True):
                require(k==tuple(int(r[key]) for key in ('seed','fleet','layout','pulse')),'Bad row')
                require(all(int(r[p+'_steps'])==0 for p in 'adrph'),'Unexpected simulation')
                counter+=int(r['f_steps'])
        print('Total FullReview38 branch steps',counter)
        if not opt.clock and archive.exists():
            keep=set(keys)
            with gzip.open(archive,'rt',encoding='ascii') as a,stats.open(encoding='ascii') as b:
                require(next(a)==next(b),'Header changed')
                for line in a:
                    k=tuple(map(int,line.split(',',4)[:4]))
                    if k in keep:
                        require(line==next(b),f'Mismatch {k}')
                        keep.remove(k)
                require(not keep and not next(b,None),'Coverage')
            print('Exact archive match')
        if opt.output:
            pack(stats,opt.output)

    print(f'PASS {8*len(keys):,} policy episodes. Total seconds including compilation {time.monotonic()-start:.2f}.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group()
    group.add_argument('--full',action='store_true')
    group.add_argument('--pilot',action='store_true')
    group.add_argument('--clock',action='store_true')
    group.add_argument('--seeds',type=int,nargs='+')
    p.add_argument('--workers',type=int,default=8)
    p.add_argument('--serial',action='store_true')
    p.add_argument('--cxx',default='g++')
    p.add_argument('--orders',type=Path,help='Write per-order exits for all policies in ticks')
    p.add_argument('--output',type=Path)
    p.add_argument('--tmp',type=Path)
    opts=p.parse_args()
    require(opts.workers>=1,'Positive number of workers required')
    run(opts)
