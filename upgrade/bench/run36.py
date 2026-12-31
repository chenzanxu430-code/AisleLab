"""Rebuild the four-way comparison from frozen inputs. Python 3.10+, C++17."""
import argparse,csv,gzip,os,subprocess,sys,tempfile,time
from pathlib import Path
from itertools import product
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'benchmark'))
sys.dont_write_bytecode=True
from replay import parameters
from episodes import windows,check_files,require,FLEETS,LAYOUTS,PULSES
def build(folder,args):
    base=(ROOT/'benchmark/fast35.cpp').read_text(encoding='utf-8-sig')
    old='{"holdout32.csv","holdout35.csv"}'
    require(base.count(old)==1,'Check input version')
    src=base.replace(old,'{"holdout35.csv"}')
    # The archived CLI has an implicit main() return. Its renamed copy is unused.
    p=src.rfind('}')
    (folder/'reference.hpp').write_text(src[:p]+'    return 0;\n}\n',encoding='utf-8')
    exe=folder/('engine36.exe' if os.name=='nt' else 'engine36')
    flags=['-O3','-std=c++17','-ffp-contract=off','-I',str(folder)]
    if not args.serial:flags+=['-fopenmp']
    subprocess.run([args.cxx,*flags,str(HERE/'engine36.cpp'),'-o',str(exe)],check=True)
    return exe
def select(w,args):
    allkeys=[k['seed'] for k in w]
    if args.full:seeds=allkeys
    elif args.clock:seeds=allkeys[::127]
    else:seeds=sorted(set(args.seeds or [972001,974230,974958]))
    require(set(seeds)<=set(allkeys),'Unknown seed')
    return list(product(seeds,FLEETS,LAYOUTS,PULSES))
def run(args):
    start=time.monotonic()
    check_files()
    w=windows()
    keys=select(w,args)
    require(args.workers>0 and not(args.full and args.inject),'Use injection on small subsets')
    require(not args.output or not args.output.exists(),'Choose a fresh output path')
    weights=parameters()
    with tempfile.TemporaryDirectory(dir=args.tmp) as tmp:
        path=Path(tmp);exe=build(path,args)
        req=path/'keys.txt';out=path/'table.csv'
        with req.open('w',encoding='ascii') as f:
            for n in FLEETS:print(weights[n,'Fixed35'],file=f)
            for key in keys:print(*key,file=f)
        print('Running',len(keys),'scenarios with four policies',flush=True)
        rounds=4 if args.clock else 0
        subprocess.run([str(exe),str(ROOT),str(req),str(out),str(rounds),str(int(args.inject))],check=True,
                       env={**os.environ,'OMP_NUM_THREADS':str(1 if args.clock else args.workers)})
        with out.open(encoding='ascii',newline='') as f:
            rows=csv.DictReader(f); hits=extra=accepted=screened=0
            for key,r in zip(keys,rows,strict=True):
                require(tuple(int(r[x]) for x in ('seed','fleet','layout','pulse'))==key,'key')
                hits+=int(r['c_hits']);extra+=int(r['g_attempt']);accepted+=int(r['g_accept'])
                screened+=int(r['u_accept'])-int(r['g_accept'])
            print(f'{hits} second hits, {extra} third reviews, {accepted} accepted, {screened} vetoed (raw grid).')
        if args.output:
            with args.output.open('xb') as stream:
                with gzip.GzipFile(filename='',fileobj=stream,mtime=0,mode='wb',compresslevel=6) as zipped:
                    # Write platform-independent LF bytes.
                    with out.open('rb') as f:
                        for line in f:zipped.write(line.replace(b'\r\n',b'\n'))
        if not args.clock and (HERE/'episodes36.csv.gz').exists() and (not args.output or args.output.resolve()!=(HERE/'episodes36.csv.gz').resolve()):
            with gzip.open(HERE/'episodes36.csv.gz','rt',encoding='ascii') as ref,out.open(encoding='ascii') as local:
                require(next(ref)==next(local),'columns')
                keep=set(keys)
                for ln in ref:
                    key=tuple(map(int,ln.split(',',4)[:4]))
                    if key in keep:
                        require(next(local)==ln,f'Different result {key}')
                        keep.remove(key)
                require(not keep and next(local,None) is None,'Scenario coverage')
            print('Archive matched exactly.')
    print(f'PASS {len(keys)*4:,} policy episodes in {time.monotonic()-start:.2f} s, including build and validation.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--full',action='store_true')
    g.add_argument('--seeds',type=int,nargs='+')
    g.add_argument('--clock',action='store_true',help='Four interleaved single-thread repeats on a fixed subset.')
    p.add_argument('--workers',type=int,default=6)
    p.add_argument('--serial',action='store_true')
    p.add_argument('--inject',action='store_true',help='Perturb stored state to test the mismatch path.')
    p.add_argument('--cxx',default='g++')
    p.add_argument('--tmp',type=Path)
    p.add_argument('--output',type=Path,help='Write a new gzipped CSV. Existing outputs are protected.')
    run(p.parse_args())
