// See run40.py for the checked adapter of the V35 plant and V37 controller.
// Reuse one numerical implementation for all nine policies in this build.
#include "policy.hpp"

namespace revision {
const string names="ghvcabdef";
constexpr const char* metrics="finish vehicleJ facilityJ rush p95 p99 maximum reviews steps branches wait clear pre95 pre99 premax pre120 pre180";
constexpr const char* changes="early late lateRush worst sumLate sumEarly over10 over24 over60 over120 over240 worstID";

void header(ostream &out,int rounds){
    out<<"seed,fleet,layout,pulse";
    for(char k:names){
        string field;
        istringstream f(metrics);while(f>>field)out<<','<<k<<'_'<<field;
        for(char ref:{'g','h','v','c'}){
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
    int delay[J],n=0,over60=0,over90=0;
    for(int j=0;j<J;j++){
        int t=s.start39[j];
        assert(t>=env.D[j].release && t<s.jobs[j] && t%2==0);
        if(env.D[j].rush)continue;
        int d=t-env.D[j].release;
        delay[n++]=d;
        over60+=d>60;over90+=d>90;
    }
    sort(delay,delay+n);
    out<<','<<delay[(95*n+99)/100-1]<<','<<delay[(99*n+99)/100-1]<<','<<delay[n-1]<<','<<over60<<','<<over90;
    for(int ref=0;ref<4;ref++){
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
    p.runReviews=code=='g';
    p.rule.guard=p.rule.route=!p.runReviews;
    p.rule.fixed=!p.runReviews && code!='h';
    p.tune.on=p.rule.fixed;
    p.tune.fixed=code=='c';
    p.tune.upgrade(code);
    return p.execute();
}

string runOne(const Job &job,int rounds, string *log){
    Output y[9];long long ns[9]={};
    // Untimed warm-up, then mirrored orders with rotating starting positions.
    // Load, map preparation, post-run scoring and serialization are excluded.
    for(int r=0;r<=rounds;r++){
        for(int j=0;j<9;j++){
            int i=r?(job.id+(r-1)/2+((r%2)?j:8-j))%9:j;
            auto start=chrono::steady_clock::now();
            auto v=dispatch(job,names[i]);
            auto dt=chrono::duration_cast<chrono::nanoseconds>(chrono::steady_clock::now()-start).count();
            if(r){
                ns[i]+=dt;
                assert(samePlant(y[i].end,v.end,job.n)&&y[i].end.steps==v.end.steps);
            }else y[i]=v;
        }
    }
    for(int i:{1,2,3,4,5,6,7,8})assert(!y[i].end.steps && !y[i].budget.branches);
    assert(samePlant(y[7].end,y[8].end,job.n)&&equal(y[7].end.start39,y[7].end.start39+J,y[8].end.start39));
    ostringstream out;out<<setprecision(16);
    out<<job.seed<<','<<job.n<<','<<job.layout<<','<<job.stress;
    Engine e(job,nullptr);
    for(int i=0;i<9;i++)record(out,y[i],y,e);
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
    if(argc<5||argc>6)throw runtime_error("engine40 ROOT REQUESTS OUTPUT ROUNDS [ORDERS]");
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
        log<<"seed,layout,pulse,id,release,rush,g,h,v,c,a,b,d,e,f\n";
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
