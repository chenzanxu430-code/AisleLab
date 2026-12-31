// The build script supplies a private copy of the checked V35 engine with its
// training-only input removed. All new policy code is in this translation unit.
#define main archived_cli
#include "reference.hpp"
#undef main
#include <chrono>
#include <tuple>
#include <memory>
using namespace std;

namespace upgrade {
enum class Mode { Fixed35, Cache36, Free36, Carry36 };

struct Ledger {
    int hits=0, saved=0, spent=0, attempt=0, accept=0, timeout=0;
    int misses=0, thirdTick=-1;
};

bool samePlant(const State &a, const State &b, int n) {
    // Omit policy counters only. None of these counters are features in Neural35.
    auto physical=[](const State &s) {
        return tie(s.clock,s.cap,s.next,s.issued,s.packed,s.finish,s.wait,
                   s.minSOC,s.veh,s.fac,s.paused);
    };
    if (physical(a)!=physical(b) || !equal(a.jobs,a.jobs+J,b.jobs)) return false;
    auto robot=[](const Robot &r) {
        return tie(r.p,r.left,r.job,r.q,r.b,r.soc,r.g,r.l,r.w);
    };
    for (int i=0;i<n;i++) if (robot(a.R[i])!=robot(b.R[i])) return false;
    return true;
}

bool samePlan(const Plan &a, const Plan &b) {
    if (a.m!=b.m) return false;
    for (int i=0;i<a.m;i++){
        auto x=a.edge[i],y=b.edge[i];
        if(tie(x.v,x.j,x.q,x.b)!=tie(y.v,y.j,y.q,y.b))return false;
    }
    return true;
}

// A winning continuation can supply at most two future defaults. Each
// checkpoint is captured in a forward simulation at the next disagreement.
struct Snapshot { State before; Plan action; };
struct Forecast {
    vector<Snapshot> checks;
    int pos=0;
    State terminal;
    bool matches(const State& s, const Plan& b, int n) const {
        return pos<int(checks.size()) && samePlant(s,checks[pos].before,n)
            && samePlan(b,checks[pos].action);
    }
};
struct Change {int early=0, late=0, lateRush=0, worst=0, sumLate=0, sumEarly=0;};
Change diff(const State &before,const State &after,const Day &orders) {
    Change r;
    for(int j=0;j<J;j++){
        int d=after.jobs[j]-before.jobs[j];
        r.early+=d<0; r.late+=d>0; r.lateRush+=d>0 && orders[j].rush;
        r.worst=max(r.worst,d); r.sumLate+=max(d,0); r.sumEarly+=max(-d,0);
    }
    return r;
}
bool six(const Score &a,const Score &b) {
    return a.rate>=b.rate && a.wh<=b.wh && a.rush<=b.rush &&
           a.p95<=b.p95 && a.p99<=b.p99 && a.maximum<=b.maximum &&
           a.utility>b.utility+1e-8;
}
struct Output { State end; Ledger budget; };
struct Policy: Engine {
    Mode mode;
    Ledger ledger;
    unique_ptr<Forecast> cache;
    int corruptAt; // negative-control test only
    Policy(const Job &j,Mode m,int inject=0):Engine(j,nullptr),mode(m),corruptAt(inject) {
        assert(j.method=="Fixed35");
    }
    // The plant, dispatch rules, weights and possible fault intervals are
    // immutable inside one Policy. No cached state crosses episode boundaries.
    bool rollout(const State& initial,const Plan& plan,Forecast &out,int points,int cap) {
        assert(cap>0 && cap<=1800);
        out.terminal=initial;
        step(out.terminal,plan);
        if(points)out.checks.reserve(points);
        return advance(out.terminal,&out,points,initial.clock+cap);
    }
    bool decide(State &s,const Plan& a,const Plan& b,int &cost) {
        assert(s.clock>=112 && D.back().release<=s.clock && s.reviews<=2);
        int number=s.reviews+1;
        if(corruptAt==number && cache && cache->pos<int(cache->checks.size()))
            cache->checks[cache->pos].before.R[0].soc++;
        bool hit=cache && cache->matches(s,b,n);
        if(number>1 && !hit) ledger.misses++;
        if(number==3 && (!hit || ledger.saved<=0 || cache->terminal.clock-s.clock>ledger.saved)){
            cache.reset();
            return false;
        }
        const bool extra=number==3;
        const int points=number==1?2:(number==2 && mode!=Mode::Cache36?1:0);
        const int limit=extra?min(1800,ledger.saved):1800;
        if(hit)ledger.hits++;
        if(number==2 && hit)ledger.saved=cache->terminal.clock-s.clock;
        auto left=make_unique<Forecast>();
        bool completed=rollout(s,a,*left,points,limit);
        cost=left->terminal.clock-s.clock;
        s.work+=J-s.issued;
        if(extra){
            ledger.attempt=1; ledger.thirdTick=s.clock;
            ledger.spent=cost; ledger.timeout=!completed;
            if(!completed){cache.reset();return false;}
        }
        if(!completed)throw runtime_error("Primary continuation did not finish");
        if(!hit){
            cache=make_unique<Forecast>();
            if(!rollout(s,b,*cache,points,1800))throw runtime_error("Default did not finish");
            cost+=cache->terminal.clock-s.clock;
            s.work+=J-s.issued;
        } else ++cache->pos;
        bool take=six(score(left->terminal),score(cache->terminal));
        if(extra && take && mode==Mode::Carry36){
            auto c=diff(cache->terminal,left->terminal,D);
            take=c.lateRush==0 && c.worst<=5;
        }
        if(extra)ledger.accept=take;
        if(take)cache=move(left);
        if(!points)cache.reset();
        return take;
    }
    bool advance(State &s,Forecast* branch,int points,int endTick) {
        // Slotted capacity and batch logic mirror Engine::run. A branch
        // always uses the default, and cannot start another review.
        while(!done(s)){
            if(s.clock>=endTick)return false;
            Plan cmd;
            if(s.issued<J || s.clock%4==0){
                int idle[N],pending[J],m=0,p=0,pressure=0;
                for(int i=0;i<n;i++){auto&r=s.R[i];if(!r.p)idle[m++]=i;else pressure+=r.p<=8;}
                if(s.issued<J)for(int j=0;j<J && D[j].release<=s.clock;j++)if(!s.jobs[j])pending[p++]=j;
                pressure+=p;
                if(s.clock%4==0&&s.clock>=s.next){
                    int old=s.cap;
                    if(old==8&&pressure>=26)s.cap=16;
                    else if(old==16&&pressure>=64)s.cap=24;
                    else if(old==16&&pressure<15)s.cap=8;
                    else if(old==24&&pressure<42)s.cap=16;
                    if(s.cap!=old)s.next=s.clock+12+(s.cap==8?8:0);
                }
                if(s.clock%2==0 && m && p){
                    Menus z;int k=route(s,pending,p,m,z.adjust);
                    z.head=&router[n==128][k];menu(s,z,pending,p);
                    Plan A,B;match(s,z,pending,p,idle,m,A,B);
                    bool pair=false;
                    for(int j=0;j<A.m;j++)pair|=A.edge[j].j!=B.edge[j].j;
                    bool eligible=pair&&s.clock>=112&&J-s.issued<=16;
                    bool check=!branch && eligible && (s.reviews<2 ||
                        (s.reviews==2 && mode!=Mode::Cache36 && cache && ledger.saved>0));
                    if(!pair||check)stations(s,z,A);
                    if(pair)stations(s,z,B);
                    if(branch && eligible && int(branch->checks.size())<points)
                        branch->checks.push_back({s,B});
                    bool useB=pair;
                    if(check){
                        int cost=0;
                        bool take=decide(s,A,B,cost);
                        if(cost){s.reviews++;s.steps+=cost;s.overrides+=take;}
                        useB=!take;
                    }
                    s.eligible+=eligible;s.pairs+=pair;s.swaps+=useB;
                    cmd=useB?B:A;
                }
            }
            step(s,cmd);
        }
        return true;
    }
    Output execute(){
        State s;
        for(int i=0;i<n;i++){
            auto&r=s.R[i];r.soc=i%17==5?93312:6480*(38+(i*37+23)%59);
            if(r.soc<116640)r.p=10;
            s.minSOC=min(s.minSOC,r.soc);
        }
        if(mode==Mode::Fixed35)Engine::run(s);
        else if(!advance(s,nullptr,0,4000))throw runtime_error("Unfinished episode");
        assert(s.issued==J && s.packed==J && s.pairs==s.swaps+s.overrides && s.reviews<=3);
        assert(2*s.reviews-ledger.hits<=4 && ledger.spent<=ledger.saved);
        return {s,ledger};
    }
};
constexpr const char* fields="finish vehicleJ facilityJ rush p95 p99 maximum reviews steps overrides eligible work hits saved spent attempt accept timeout early late lateRush worst sumLate sumEarly same";
constexpr const char* labels[]={"f","c","u","g"};
void header(ostream &out){
    out<<"seed,fleet,layout,pulse";
    for(auto s:labels){
        istringstream in(fields);string v;
        while(in>>v)out<<','<<s<<'_'<<v;
    }
    out<<"\n";
}
void record(ostream &o,const Output &y,const Output &base,const Engine &e){
    const auto&s=y.end;auto a=e.score(s);auto d=diff(base.end,s,e.D);
    auto l=y.budget;
    assert(l.misses==0 && s.steps==base.end.steps-l.saved+l.spent);
    assert(s.work<=base.end.work && s.reviews==base.end.reviews+l.attempt);
    assert(!l.accept || six(a,e.score(base.end)));
    assert(l.accept || samePlant(s,base.end,e.n));
    o<<','<<s.finish<<','<<s.veh<<','<<s.fac<<','<<a.rush<<','<<a.p95<<','<<a.p99<<','<<a.maximum
     <<','<<s.reviews<<','<<s.steps<<','<<s.overrides<<','<<s.eligible<<','<<s.work
     <<','<<l.hits<<','<<l.saved<<','<<l.spent<<','<<l.attempt<<','<<l.accept<<','<<l.timeout
     <<','<<d.early<<','<<d.late<<','<<d.lateRush<<','<<d.worst<<','<<d.sumLate<<','<<d.sumEarly
     <<','<<(d.late+d.early==0);
}
string runOne(const Job &job,int rounds,bool inject){
    ostringstream out;out<<setprecision(16);
    out<<job.seed<<','<<job.n<<','<<job.layout<<','<<job.stress;
    Output y[4];long long ns[4]={};
    for(int r=0;r<max(1,rounds);r++){
        for(int p=0;p<4;p++){
            int i=rounds?(job.id+r/2+(r%2?3-p:p))%4:p;
            auto start=chrono::steady_clock::now();
            y[i]=Policy(job,Mode(i)).execute();
            ns[i]+=chrono::duration_cast<chrono::nanoseconds>(chrono::steady_clock::now()-start).count();
        }
    }
    Engine engine(job,nullptr);
    for(int i=0;i<4;i++)record(out,y[i],y[0],engine);
    assert(samePlant(y[0].end,y[1].end,job.n));
    auto d=diff(y[0].end,y[3].end,engine.D);
    assert(!d.lateRush && d.worst<=5);
    assert(y[2].budget.spent==y[3].budget.spent && y[3].budget.accept<=y[2].budget.accept);
    if(rounds)for(auto t:ns)out<<','<<t;
    if(inject && y[0].end.reviews==2){
        // Perturb the cached battery by one joule, never the live plant.
        auto miss=Policy(job,Mode::Carry36,2).execute();
        assert(miss.budget.misses==1 && miss.budget.hits==0 && !miss.budget.attempt);
        assert(samePlant(miss.end,y[0].end,job.n) && miss.end.steps==y[0].end.steps);
        if(y[3].budget.attempt){
            auto stale=Policy(job,Mode::Carry36,3).execute();
            assert(stale.budget.misses==1 && !stale.budget.spent && samePlant(stale.end,y[0].end,job.n));
        }
    }
    return out.str();
}
} // namespace upgrade
int main(int argc,char**argv){
    using namespace upgrade;
    if(argc!=6)throw runtime_error("engine36 ROOT REQUESTS OUTPUT ROUNDS INJECT");
    load(argv[1]);ifstream in(argv[2]);vector<Job>jobs;Model weights[2];
    for(auto &m:weights)for(double&v:m.v)if(!(in>>v)||!isfinite(v))throw runtime_error("weights");
    bool compiled[2]={};int seed,n,layout,pulse;
    while(in>>seed>>n>>layout>>pulse){
        if(!demand.count(seed)||(n!=32&&n!=128)||layout<1||layout>8||pulse<0||pulse>1)
            throw runtime_error("Scenario key");
        int part=n==128;
        jobs.push_back({int(jobs.size()),n,seed,layout,"Fixed35",pulse,weights[part]});
        if(!compiled[part]){Engine(jobs.back(),nullptr).compile();compiled[part]=true;}
    }
    if(!in.eof()||jobs.empty())throw runtime_error("Invalid requests");
    int rounds=stoi(argv[4]);bool inject=stoi(argv[5])!=0;
    ofstream out(argv[3]);if(!out)throw runtime_error("Cannot open output");
    if(rounds){
        ostringstream h;header(h);
        auto s=h.str();s.pop_back();out<<s<<",f_ns,c_ns,u_ns,g_ns\n";
    } else header(out);
    const int batch=768;
    for(int j=0;j<int(jobs.size());j+=batch){
        int m=min(batch,int(jobs.size())-j);
        vector<string> lines(m);
        #pragma omp parallel for schedule(dynamic,4)
        for(int i=0;i<m;i++)lines[i]=runOne(jobs[i+j],rounds,inject);
        for(auto &v:lines)out<<v<<'\n';
        out.flush();
        if(!out)throw runtime_error("CSV write");
    }
}
