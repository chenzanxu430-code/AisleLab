// See run38.py for the checked adapter of the V35 plant and V37 controller.
// Reuse one numerical implementation for all eight policies in this build.
#include "policy.hpp"

namespace revision {
const string names="gmadrpfh";
constexpr const char* metrics="finish vehicleJ facilityJ rush p95 p99 maximum reviews steps branches wait clear";
constexpr const char* changes="early late lateRush worst sumLate sumEarly over10 over24 over60 over120 over240 worstID";

void header(ostream &out,int rounds){
    out<<"seed,fleet,layout,pulse";
    for(char k:names){
        string field;
        istringstream f(metrics);while(f>>field)out<<','<<k<<'_'<<field;
        for(char ref:{'g','m'}){
            istringstream s(changes);while(s>>field)out<<','<<k<<'_'<<ref<<'_'<<field;
        }
    }
    if(rounds)for(char k:names)out<<','<<k<<"_ns";
    out<<'\n';
}

void record(ostream &out,const Output &value,const Output *base,const Engine &env){
    auto &s=value.end;
    auto a=env.score(s);
    out<<','<<s.finish<<','<<s.veh<<','<<s.fac<<','<<a.rush<<','<<a.p95<<','<<a.p99<<','<<a.maximum
       <<','<<s.reviews<<','<<s.steps<<','<<value.budget.branches<<','<<s.wait<<','<<s.clock;
    for(int ref=0;ref<2;ref++){
        auto &before=base[ref].end;
        auto d=diff(before,s,env.D);
        out<<','<<d.early<<','<<d.late<<','<<d.lateRush<<','<<d.worst<<','<<d.sumLate<<','<<d.sumEarly;
        int cut[5]={5,12,30,60,120}, n[5]={},id=0;
        for(int j=0;j<J;j++){
            assert(s.jobs[j]>0 && before.jobs[j]>0);
            int delta=s.jobs[j]-before.jobs[j];
            for(int k=0;k<5;k++)n[k]+=delta>cut[k];
            if(!id && d.worst>0 && delta==d.worst)id=j+1;
        }
        for(int v:n)out<<','<<v;
        out<<','<<id;
    }
}

Output dispatch(const Job &job,char code){
    Policy p(job,code=='g'?Carry36:Main37);
    p.runReviews=code=='g'||code=='m'||code=='f';
    p.rule.guard=code=='r'||code=='p'||code=='f'||code=='h';
    p.rule.fixed=code=='p';
    p.rule.route=code=='d'||code=='p'||code=='f'||code=='h';
    return p.execute();
}

string runOne(const Job &job,int rounds, string *log){
    Output y[8];long long ns[8]={};
    // Untimed warm-up, then mirrored orders with rotating starting positions.
    // Load, map preparation, post-run scoring and serialization are excluded.
    for(int r=0;r<=rounds;r++){
        for(int j=0;j<8;j++){
            int i=r?(job.id+(r-1)/2+((r%2)?j:7-j))%8:j;
            auto start=chrono::steady_clock::now();
            auto v=dispatch(job,names[i]);
            auto dt=chrono::duration_cast<chrono::nanoseconds>(chrono::steady_clock::now()-start).count();
            if(r){
                ns[i]+=dt;
                assert(samePlant(y[i].end,v.end,job.n)&&y[i].end.steps==v.end.steps);
            }else y[i]=v;
        }
    }
    for(int i:{2,3,4,5,7})assert(!y[i].end.steps && !y[i].budget.branches);
    if(!y[1].end.overrides)assert(samePlant(y[1].end,y[2].end,job.n));
    if(!y[6].end.overrides)assert(samePlant(y[6].end,y[7].end,job.n));
    ostringstream out;out<<setprecision(16);
    out<<job.seed<<','<<job.n<<','<<job.layout<<','<<job.stress;
    Engine e(job,nullptr);
    for(int i=0;i<8;i++)record(out,y[i],y,e);
    if(rounds)for(auto v:ns)out<<','<<v;
    if(log){
        ostringstream detail;
        for(int j=0;j<J;j++){
            detail<<job.seed<<','<<job.layout<<','<<job.stress<<','<<j+1<<','<<e.D[j].release<<','<<e.D[j].rush;
            for(const auto &v:y)detail<<','<<v.end.jobs[j];
            detail<<'\n';
        }
        *log=detail.str();
    }
    return out.str();
}
} // namespace revision
int main(int argc,char**argv){
    using namespace revision;
    if(argc<5||argc>6)throw runtime_error("engine38 ROOT REQUESTS OUTPUT ROUNDS [ORDERS]");
    load(argv[1]);ifstream in(argv[2]);vector<Job>jobs;Model weights;
    for(double&v:weights.v)if(!(in>>v)||!isfinite(v))throw runtime_error("weight input");
    int seed,n,layout,pulse;
    while(in>>seed>>n>>layout>>pulse){
        if(!demand.count(seed)||n!=128||layout<1||layout>8||pulse<0||pulse>1)throw runtime_error("Invalid key");
        jobs.push_back({int(jobs.size()),n,seed,layout,"Fixed35",pulse,weights});
    }
    if(!in.eof()||jobs.empty())throw runtime_error("Invalid requests");
    Engine(jobs.front(),nullptr).compile();
    int rounds=stoi(argv[4]);
    ofstream out(argv[3]),log;
    if(!out)throw runtime_error("Output");
    header(out,rounds);
    if(argc==6){
        log.open(argv[5]);if(!log)throw runtime_error("Order file");
        log<<"seed,layout,pulse,id,release,rush,g,m,a,d,r,p,f,h\n";
    }
    const int batch=384;
    for(int j=0;j<int(jobs.size());j+=batch){
        int m=min(batch,int(jobs.size())-j);
        vector<string> lines(m),extra(m);
        #pragma omp parallel for schedule(dynamic,4)
        for(int i=0;i<m;i++)lines[i]=runOne(jobs[i+j],rounds,argc==6?&extra[i]:nullptr);
        for(int i=0;i<m;i++){out<<lines[i]<<'\n';if(argc==6)log<<extra[i];}
        out.flush();if(!out||(argc==6&&!log))throw runtime_error("CSV write");
        if(j%(batch*16)==0)cerr<<j+m<<" / "<<jobs.size()<<endl;
    }
}
