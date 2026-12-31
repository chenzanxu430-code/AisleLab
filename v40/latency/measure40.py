"""Time only outer dispatch ticks. All compiler edits target a temporary copy."""
import argparse
import csv
import gzip
import itertools
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
V40 = HERE.parent
ROOT = V40.parent
NAMES = {"g":"Carry36","h":"Main38","v":"Main39","c":"Fixed39","a":"NoGroup40",
         "b":"NoSlack40","d":"NoRoute40","e":"NoFast40","f":"Main40"}
sys.dont_write_bytecode = True


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def selection(shared=False):
    with (ROOT/"data/windows35.csv").open(encoding="utf-8-sig",newline="") as file:
        index = list(csv.DictReader(file))[::127]
    keys = []
    for w in index:
        seed = int(w["seed"])
        for l,p in itertools.product(range(1,9),(0,1)):
            if seed in (974517,974189,973785,974507,972725,974125,974833,972788,972128) or (int(w["day"])<=120 and l<=5) or (p and not int(w["changed"])):
                continue
            keys.append((seed,128,l,p))
    check(len(keys)==291 and sum(k[3] for k in keys)==132,"Clock sample")
    folder = V40/"shared" if shared else V40
    with gzip.open(folder/"clock40.csv.gz","rt",encoding="ascii",newline="") as file:
        reader = csv.reader(file)
        next(reader)
        sample = [tuple(map(int,row[:4])) for row in reader]
        include = set(keys)
        check(len(sample)==384 and [k for k in sample if k in include]==keys,"Clock order")
    return keys


def replace(src,old,new):
    check(src.count(old)==1,"Unexpected source at "+old[:48])
    return src.replace(old,new)


def staged(tmp):
    (tmp/"benchmark").mkdir()
    (tmp/"v37").mkdir()
    (tmp/"v38").mkdir()
    (tmp/"v40").mkdir()
    for file in ("benchmark/fast35.cpp","v38/admission38.hpp","v38/run38.py",
                 "v40/run40.py","v40/protection40.hpp","v40/matching40.hpp"):
        shutil.copyfile(ROOT/file,tmp/file)
    policy = (ROOT/"v37/engine37.cpp").read_text("utf-8")
    policy = replace(policy,"namespace revision {","""namespace revision {
struct Cycle { int tick, issued, work; long long ns; };
static vector<Cycle> ticks;""")
    policy = replace(policy,"            Plan cmd;","""            const int before=s.issued, work=s.steps;
            chrono::steady_clock::time_point start;
            if(!branch && before<J && s.clock%2==0) start=chrono::steady_clock::now();
            Plan cmd;""")
    policy = replace(policy,"            step(s,cmd);","""            step(s,cmd);
            if(!branch && s.issued>before){
                auto end=chrono::steady_clock::now();
                assert(s.clock%2==1 && before<J);
                auto ns=chrono::duration_cast<chrono::nanoseconds>(end-start).count();
                ticks.push_back({s.clock-1,s.issued-before,s.steps-work,ns});
            }""")
    (tmp/"v37/engine37.cpp").write_text(policy,encoding="utf-8")
    engine = (V40/"engine40.cpp").read_text("utf-8")
    check('names="ghvcabdef"' in engine,"Unexpected policy order")
    engine = replace(engine,"""if(rounds)for(char k:names)out<<','<<k<<"_ns";""",
                     """for(char k:names)out<<','<<k<<"_cycles";""")
    left = engine.index("string runOne(")
    right = engine.index("} // namespace revision",left)
    engine = engine[:left]+DRIVER+engine[right:]
    (tmp/"v40/engine40.cpp").write_text(engine,encoding="utf-8")


DRIVER = r"""
string runOne(const Job &job,int rounds,string *){
    assert(rounds==4);
    Output y[9];
    vector<Cycle> logs[9][5];
    ticks.reserve(J);
    for(int r=0;r<=rounds;r++){
        for(int j=0;j<9;j++){
            int i=r?(job.id+(r-1)/2+(r%2?j:8-j))%9:j;
            ticks.clear();
            auto v=dispatch(job,names[i]);
            if(!r)y[i]=v;
            else{
                assert(samePlant(y[i].end,v.end,job.n));
                assert(y[i].end.steps==v.end.steps && y[i].end.reviews==v.end.reviews);
                assert(y[i].budget.branches==v.budget.branches);
                assert(equal(y[i].end.start39,y[i].end.start39+J,v.end.start39));
                assert(logs[i][0].size()==ticks.size());
            }
            logs[i][r]=ticks;
        }
    }
    assert(samePlant(y[7].end,y[8].end,job.n));
    assert(equal(y[7].end.start39,y[7].end.start39+J,y[8].end.start39));
    ostringstream out;out<<setprecision(16)<<job.seed<<','<<job.n<<','<<job.layout<<','<<job.stress;
    Engine env(job,nullptr);
    for(auto &v:y)record(out,v,y,env);
    for(auto &series:logs){
        out<<',';
        for(size_t j=0;j<series[0].size();j++){
            const auto &t=series[0][j];
            if(j)out<<' ';
            out<<t.tick<<':'<<t.issued<<':'<<t.work;
            for(int r=1;r<=rounds;r++){
                const auto &u=series[r][j];
                assert(t.tick==u.tick && t.issued==u.issued && t.work==u.work);
                out<<':'<<u.ns;
            }
        }
    }
    return out.str();
}
"""


def run(opt):
    keys = selection(opt.shared)
    check(not opt.output.exists(),"Choose a fresh .csv.gz path")
    with tempfile.TemporaryDirectory(dir=opt.tmp) as folder:
        tmp = Path(folder)
        staged(tmp)
        sys.path[:0] = [str(tmp/"v40"),str(ROOT/"benchmark")]
        import run40
        run40.check_files()
        # Keep SIMD directives enabled and restrict the host to one worker.
        opt.serial = False
        exe = run40.compile40(tmp,opt)
        check((tmp/"protection40.hpp").is_file()==opt.shared,"Wrong shared-kernel configuration")
        source,out = tmp/"keys.txt",tmp/"timed.csv"
        with source.open("w",encoding="ascii") as f:
            print(run40.parameters()[128,"Fixed35"],file=f)
            for key in keys:
                print(*key,file=f)
        subprocess.run([str(exe),str(ROOT),str(source),str(out),"4"],check=True,
                       env={**os.environ,"OMP_NUM_THREADS":"1","OMP_THREAD_LIMIT":"1","OMP_DYNAMIC":"FALSE"})
        run40.pack(out,opt.output)
    print("Stored",opt.output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path,help="New timing archive, .csv.gz")
    parser.add_argument("--tmp",type=Path)
    parser.add_argument("--cxx",default="g++")
    parser.add_argument("--shared",action="store_true",help="Offer the same kernels to all except NoFast40")
    run(parser.parse_args())
