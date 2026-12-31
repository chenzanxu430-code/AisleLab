"""Replay V40 with the archived plant. Python 3.10+ and a C++17 compiler."""
import argparse, csv, gzip, lzma, os, subprocess, sys, tempfile, time
from pathlib import Path
from itertools import product

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'benchmark'))
sys.dont_write_bytecode=True
from episodes import windows, check_files, require
from replay import parameters

sys.path.insert(0,str(ROOT/'v38'))
from run38 import prev_source

def compile40(tmp,opt):
    # Reuse the exact V37 baseline adapter. The staged source has checked,
    # unique insertion points. The files in the legacy trees stay untouched.
    src=prev_source()
    def patch(src, before, after):
        require(src.count(before)==1,'Unexpected legacy code at '+before[:45])
        return src.replace(before,after)
    for before,after in (
        ('struct State{','struct State{\n    int line38[N]={};'),
        ('struct Engine{','#include "protection40.hpp"\nstruct Engine{\n    Protection38 rule;\n    Candidate40 tune;'),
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

    policy=(ROOT/'v37/engine37.cpp').read_text('utf8').split('constexpr const char* fields=')[0]
    for before,after in (
        ('if (physical(a)!=physical(b)', 'if(!equal(a.line38,a.line38+n,b.line38))return false;\n    if (physical(a)!=physical(b)'),
        ('Mode mode;', 'Mode mode;\n    bool runReviews=true;'),
        ('bool check=!branch','bool check=runReviews && !branch'),
        ('if(urgent&&rushGuard){','if((urgent&&rushGuard)||(!urgent&&rule.route)){'),
        ('1000*M.f[o.slot][v]+M.proxy', '1000*M.f[o.slot][v]+(urgent?1:100)*M.proxy'),
        ('if(rushGuard)delay+=600*', 'if(rushGuard)delay+=(rule.route?70:600)*')):
        policy=patch(policy,before,after)

    src=patch(src,'int line38[N]={};','int line38[N]={}, start39[J]={};')
    src=patch(src,'s.jobs[e.j]=-1;', 's.start39[e.j]=t;s.jobs[e.j]=-1;')
    src=patch(src,'int add[J]={}', 'int credit[J]={},risk[J]={};int add[J]={}')
    src=patch(src,'                add[j]+=shift[j];','''                if(tune.on && !o.rush){
                    int span=M.complete[plane][slot];
                    risk[j]=tune.excess(t-o.release,count,span,best);
                    credit[j]=tune.W*risk[j];
                    shift[j]+=tune.stage(J-s.issued,count,best,span);
                    if(tune.pool)shift[j]+=credit[j]*tune.A/100;
                }
                add[j]+=shift[j];''')
    src=patch(src,'partial_sort(rank,rank+p-m,rank+u);','''if(tune.on && tune.pool && count>p){
            for(int i=0;i<u;i++)rank[i].first-=tune.Q*risk[rank[i].second];
        }
        partial_sort(rank,rank+p-m,rank+u);''')
    # Favor service now, without changing the number of deferred slots.
    src=patch(src,'-68000*o.rush;', '-68000*o.rush-(tune.on && tune.match?credit[j]:0);')
    src=patch(src,'rule.priority(o.rush,t-o.release,s.line38[i])','''rule.priority(o.rush,t-o.release,s.line38[i])+(tune.on?
                        tune.Rush*o.rush+(r.p==4?tune.Jq*r.l:tune.Kb*r.w):0)''')
    policy=patch(policy,'(urgent?1:100)*M.proxy','(urgent?1:(tune.on&&tune.route?tune.Y:100))*M.proxy')
    policy=patch(policy,'(rule.route?70:600)','(rule.route?(tune.on&&tune.route?tune.Z:70):600)')
    policy=patch(policy,'if(slack)over-=130;', '''if(slack)over-=130;
            if(tune.on && tune.route){
                if(!urgent)over+=tune.V;
                home+=urgent?tune.H2:tune.D;
            }''')
    policy=patch(policy,'delay+=125*max','delay+=(tune.on&&tune.route?tune.X:125)*max')
    policy=patch(policy,'if(!urgent && z.b[b]>=4','''if(!urgent && tune.on && tune.route)
                        delay+=tune.Protect*max(0,11*z.b[b]-ab);
                    if(!urgent && z.b[b]>=4''')
    # Preserve original order IDs. Give the first ordinary order in each
    # backlogged pickup slot more weight as work drains.
    src=patch(src,'int agents[4],pool[16];','''if(tune.group && J-s.issued<=tune.To){
            int demand[73]={};
            for(int i=0;i<count;i++){
                const auto&o=D[pending[i]];
                if(!o.rush)++demand[o.slot];
            }
            bool lead[73]={};
            for(int i=0;i<count;i++){
                int j=pending[i];const auto&o=D[j];int a=o.slot;
                if(o.rush || demand[a]<2)continue;
                int gain=min(5,demand[a]-1)*tune.Group+(!lead[a]?tune.Same:0);
                add[j]+=gain;shift[j]+=gain;lead[a]=true;
            }
        }
        int agents[4],pool[16];''')
    # Optional contiguous column reductions. Busy columns are masked, and
    # sub-72 readiness is the same eligibility test as the scalar path.
    src=patch(src,'// Minima on repeated locations', '''alignas(64) int mask[N],eta40[N];
            bool dense=tune.fast && n==128 && avail>=20;
            if(dense)for(int v=0;v<n;v++){
                mask[v]=s.R[v].p?1000:0;
                eta40[v]=s.R[v].p && soon[v]<72?soon[v]:1000;
            }
            // Minima on repeated locations''')
    src=patch(src,'int best=1000;\n                for(int y=0;y<avail;y++){','''int best=1000;
                if(dense){
                    int ready=1000;
                    #pragma omp simd reduction(min:best,ready)
                    for(int v=0;v<128;v++){
                        int f=M.f[slot][v];
                        ret[v]=min(ret[v],f);
                        best=min(best,f+mask[v]);
                        ready=min(ready,f+eta40[v]);
                    }
                    local[slot]=best;
                    if(hybrid)saving[slot]=max(0,best-ready);
                    continue;
                }
                for(int y=0;y<avail;y++){''')
    src=patch(src,'for(int r=0;r<m;r++){\n            int best=1000000000,bv=-1,bj=-1;', '''bool batch=tune.fast && n==128 && avail>=20 && count>=12;
        if(batch){
            fill_n(cost,128,1000000000);
            fill_n(winner,128,-1);
            // Jobs arrive in the same order as the scalar scans. Strict
            // improvement preserves all ties. Only idle columns are used.
            for(int i=0;i<count;i++){
                auto b=bid[i];const int j=pending[i];
                #pragma omp simd
                for(int v=0;v<128;v++){
                    int val=1000*b.f[v]+b.anchor*b.back[v]+b.offset;
                    if(val<cost[v])winner[v]=j;
                    cost[v]=min(val,cost[v]);
                }
            }
            for(int y=0;y<avail;y++)cost[idle[y]]-=ret[idle[y]];
        }
        for(int r=0;r<m;r++){
            int best=1000000000,bv=-1,bj=-1;''')
    src=patch(src,'if(!r || seen[winner[v]])','if((!r && !batch) || (r && seen[winner[v]]))')
    src='#if defined(__x86_64__) && defined(__GNUC__)\n#include <immintrin.h>\n#endif\n'+src
    src=patch(src,'struct Job{','#include "matching40.hpp"\nstruct Job{')
    for height in ('m','p'):
        src=patch(src,'solve(mat,'+height+',p,cols,true);','assign40(mat,'+height+',p,cols,tune.fast);')
    # Avoid running the dense path when only a few robots are idle.
    src=src.replace('avail>=20','avail>=52')
    if getattr(opt,'shared',False):
        # Force identical scan and assignment kernels for all controllers
        # except the deliberate scalar ablation. Dispatch rules stay fixed.
        cfg=(HERE/'protection40.hpp').read_text('utf-8')
        cfg=patch(cfg,"void upgrade(char code){","void upgrade(char code){ fast=code!='e';")
        (tmp/'protection40.hpp').write_text(cfg,encoding='utf-8')
    (tmp/'reference.hpp').write_text(src,encoding='utf-8')
    (tmp/'policy.hpp').write_text(policy+'\n}\n',encoding='utf-8')
    exe=tmp/('engine40.exe' if os.name=='nt' else 'engine40')
    flags=['-std=c++17','-O3','-ffp-contract=off','-I',str(tmp),'-I',str(HERE),'-I',str(ROOT/'v38')]
    if not opt.serial:flags.append('-fopenmp')
    subprocess.run([opt.cxx,*flags,str(HERE/'engine40.cpp'),'-o',str(exe)],check=True)
    return exe

def keyset(w,opt):
    ids=[row['seed'] for row in w]
    levels=range(1,9)
    if opt.full: pass
    elif opt.clock:ids=ids[::127]
    elif opt.pilot:
        ids=[r['seed'] for r in w if r['day']<=120][::18]
        levels=range(1,6)
    else:ids=sorted(set(opt.seeds or [974189,974517,973785,974507,972725,974125,974833,972788,972128]))
    return list(product(ids,[128],levels,(0,1)))

def pack(src,dest):
    if dest.suffix=='.xz':
        with lzma.open(dest,'xb',preset=5) as out,src.open('rb') as f:
            for line in f:out.write(line.replace(b'\r\n',b'\n'))
        return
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
        exe=compile40(tmp,opt)
        inp=tmp/'keys.txt'; stats=tmp/'table.csv'
        with inp.open('w',encoding='ascii') as f:
            print(parameters()[128,'Fixed35'],file=f)
            for k in keys:print(*k,file=f)
        print(len(keys),'paired scenarios, nine policies',flush=True)
        subprocess.run([str(exe),str(ROOT),str(inp),str(stats),'4' if opt.clock else '0']+([str(opt.orders)] if opt.orders else []),
            check=True,env={**os.environ,'OMP_NUM_THREADS':str(1 if opt.clock else opt.workers)})
        archive=HERE/'episodes40.csv.xz'
        with stats.open('r',encoding='ascii',newline='') as f:
            counter=0
            for k,r in zip(keys,csv.DictReader(f),strict=True):
                require(k==tuple(int(r[key]) for key in ('seed','fleet','layout','pulse')),'Bad row')
                require(all(int(r[p+'_steps'])==0 for p in 'hvcabdef'),'Unexpected simulation')
                counter+=int(r['f_steps'])
        print('Total Main40 branch steps',counter)
        if not opt.clock and archive.exists():
            keep=set(keys)
            with lzma.open(archive,'rt',encoding='ascii') as a,stats.open(encoding='ascii') as b:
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

    print(f'PASS {9*len(keys):,} policy episodes. Total seconds including compilation {time.monotonic()-start:.2f}.')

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
    p.add_argument('--shared',action='store_true',help='Give the same accelerated matching to legacy controls')
    opts=p.parse_args()
    require(opts.workers>=1,'Positive number of workers required')
    run(opts)
