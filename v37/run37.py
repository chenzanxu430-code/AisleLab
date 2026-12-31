"""Replay V37 with the archived plant. Python 3.10+ and a C++17 compiler."""
import argparse, csv, gzip, hashlib, os, subprocess, sys, tempfile, time
from pathlib import Path
from itertools import product

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'benchmark'))
sys.dont_write_bytecode=True
from episodes import windows, check_files, require
from replay import parameters

def compile37(tmp,opt):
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
    (tmp/'reference.hpp').write_text(src[:src.rfind('}')]+'    return 0;\n}\n',encoding='utf-8')
    exe=tmp/('engine37.exe' if os.name=='nt' else 'engine37')
    flags=['-std=c++17','-O3','-ffp-contract=off','-I',str(tmp)]
    if not opt.serial:flags.append('-fopenmp')
    subprocess.run([opt.cxx,*flags,str(HERE/'engine37.cpp'),'-o',str(exe)],check=True)
    return exe

def keyset(w,opt):
    ids=[row['seed'] for row in w]
    levels=range(1,9)
    if opt.full: pass
    elif opt.clock:ids=ids[::127]
    elif opt.pilot:
        ids=[r['seed'] for r in w if r['day']<=120][::18]
        levels=range(1,6)
    else:ids=sorted(set(opt.seeds or [972001,972222,972240]))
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
        diag=opt.output.with_name(opt.output.name.split('.')[0]+'-diagnostics.csv.gz')
        require(not opt.output.exists() and not diag.exists(),'Use a new output name')
    with tempfile.TemporaryDirectory(dir=opt.tmp) as tmp:
        tmp=Path(tmp)
        exe=compile37(tmp,opt)
        inp=tmp/'keys.txt'; stats=tmp/'table.csv'; aux=tmp/'diag.csv'
        with inp.open('w',encoding='ascii') as f:
            print(parameters()[128,'Fixed35'],file=f)
            for k in keys:print(*k,file=f)
        print(len(keys),'paired scenarios, eight policies',flush=True)
        subprocess.run([str(exe),str(ROOT),str(inp),str(stats),'4' if opt.clock else '0',str(aux)],
            check=True,env={**os.environ,'OMP_NUM_THREADS':str(1 if opt.clock else opt.workers)})
        archive=HERE/'episodes37.csv.gz'
        with stats.open('r',encoding='ascii',newline='') as f:
            counter=0
            for k,r in zip(keys,csv.DictReader(f),strict=True):
                require(k==tuple(int(r[key]) for key in ('seed','fleet','layout','pulse')),'Bad row')
                require(int(r['b_steps'])<=min(int(r['f_steps']),int(r['g_steps'])),'Tight cap breach')
                counter+=int(r['m_accept'])
        print('Accepted extra trials on raw grid',counter)
        if not opt.clock and archive.exists():
            # Verify both tables, including the urgent-job snapshot used by
            # the diagnosis. Do not let a missing row hide in a subset run.
            for ref,actual,columns in [(archive,stats,4),(HERE/'episodes37-diagnostics.csv.gz',aux,3)]:
                keep=set(keys)
                with gzip.open(ref,'rt',encoding='ascii') as a,actual.open(encoding='ascii') as b:
                    require(next(a)==next(b),'Header changed')
                    for line in a:
                        k=tuple(map(int,line.split(',',columns)[:columns]))
                        if columns==3:k=(k[0],128,k[1],k[2])
                        if k in keep:
                            require(line==next(b),f'Mismatch {ref.name} {k}')
                            keep.remove(k)
                    require(not keep and not next(b,None),f'Coverage {ref.name}')
            print('Exact archive match including diagnostics')
        if opt.output:
            pack(stats,opt.output)
            pack(aux,diag)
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
    p.add_argument('--output',type=Path)
    p.add_argument('--tmp',type=Path)
    opts=p.parse_args()
    require(opts.workers>=1,'Positive number of workers required')
    run(opts)
