"""Time only outer dispatch ticks. All compiler edits target a temporary copy."""
import argparse
import csv
import gzip
import itertools
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
V38 = HERE.parent
ROOT = V38.parent
NAMES = {"g":"Carry36", "m":"Main37", "h":"Main38"}
sys.dont_write_bytecode = True


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def selection():
    with (ROOT/"data/windows35.csv").open(encoding="utf-8-sig",newline="") as file:
        index = list(csv.DictReader(file))[::127]
    keys = []
    for w in index:
        seed = int(w["seed"])
        for l,p in itertools.product(range(1,9),(0,1)):
            if seed==974517 or (int(w["day"])<=120 and l<=5) or (p and not int(w["changed"])):
                continue
            keys.append((seed,128,l,p))
    check(len(keys)==297 and sum(k[3] for k in keys)==135,"Clock sample")
    with gzip.open(V38/"clock38.csv.gz","rt",encoding="ascii",newline="") as file:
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
    for file in ("benchmark/fast35.cpp","v38/admission38.hpp"):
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
    engine = (V38/"engine38.cpp").read_text("utf-8")
    engine = replace(engine,'names="gmadrpfh"','names="gmh"')
    engine = replace(engine,"""if(rounds)for(char k:names)out<<','<<k<<"_ns";""",
                     """for(char k:names)out<<','<<k<<"_cycles";""")
    left = engine.index("string runOne(")
    right = engine.index("} // namespace revision",left)
    engine = engine[:left]+DRIVER+engine[right:]
    (tmp/"v38/engine38.cpp").write_text(engine,encoding="utf-8")


DRIVER = r"""
string runOne(const Job &job,int rounds,string *){
    assert(rounds==4);
    Output y[3];
    vector<Cycle> logs[3][5];
    ticks.reserve(J);
    for(int r=0;r<=rounds;r++){
        for(int j=0;j<3;j++){
            int i=r?(job.id+(r-1)/2+(r%2?j:2-j))%3:j;
            ticks.clear();
            auto v=dispatch(job,names[i]);
            if(!r)y[i]=v;
            else{
                assert(samePlant(y[i].end,v.end,job.n));
                assert(y[i].end.steps==v.end.steps && y[i].end.reviews==v.end.reviews);
                assert(logs[i][0].size()==ticks.size());
            }
            logs[i][r]=ticks;
        }
    }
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
    sys.path.insert(0,str(V38))
    import run38
    run38.check_files()
    keys = selection()
    check(not opt.output.exists(),"Choose a fresh .csv.gz path")
    with tempfile.TemporaryDirectory(dir=opt.tmp) as folder:
        tmp = Path(folder)
        staged(tmp)
        run38.ROOT,run38.HERE = tmp,tmp/"v38"
        opt.serial = True
        exe = run38.compile38(tmp,opt)
        source,out = tmp/"keys.txt",tmp/"timed.csv"
        with source.open("w",encoding="ascii") as f:
            print(run38.parameters()[128,"Fixed35"],file=f)
            for key in keys:
                print(*key,file=f)
        subprocess.run([str(exe),str(ROOT),str(source),str(out),"4"],check=True)
        run38.pack(out,opt.output)
    print("Stored",opt.output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path,help="New timing archive, .csv.gz")
    parser.add_argument("--tmp",type=Path)
    parser.add_argument("--cxx",default="g++")
    run(parser.parse_args())
