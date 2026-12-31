// The build script supplies a private copy of the checked V35 engine with its
// training-only input removed. Two zero-default hooks vary the early matching bids.
#define main archived_cli
#include "reference.hpp"
#undef main
#include <chrono>
#include <tuple>
#include <memory>
using namespace std;

namespace revision {
enum Mode { Fixed35, Carry36, AdaptOnly37, NoRush37, NoEnergy37, FixedCap37, Main37, Tight37 };

struct Ledger {
    int hits=0, saved=0, spent=0, attempt=0, accept=0, timeout=0;
    int branches=0,cap=-1,early=0,late=0,worst=0,rush=0,finish=0,safe=0,halt=0;
    int activeRush=0,waitingRush=0;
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
    int budget;
    Policy(const Job &j,Mode m,int allowance=800): Engine(j,nullptr),mode(m),budget(allowance) {
        assert(j.method=="Fixed35" && allowance>=0 && allowance<=800);
        if(mode>=NoRush37) {
            configure37(m);
        }
    }
    // The plant, dispatch rules, weights and possible fault intervals are
    // immutable inside one Policy. No cached state crosses episode boundaries.
    bool rollout(const State& initial,const Plan& plan,Forecast &out,int points,int cap) {
        assert(cap>0 && cap<=budget); ++ledger.branches;
        out.terminal=initial;
        step(out.terminal,plan);
        if(points)out.checks.reserve(points);
        return advance(out.terminal,&out,points,initial.clock+cap);
    }
    void configure37(Mode m) {
        // Staged bids in the same units as V35. See the header adapter in run37.py.
        middle37=260; early37=(m!=NoEnergy37);
    }
    void plan37(const State&s,const Menus&z,Plan&X)const{
        const int *coeff=z.head->coeff,*ucoeff=z.head->urgent,*r=z.head->r;
        if(mode<NoRush37){stations(s,z,X);return;}
        bool rushGuard=mode!=NoRush37, save=mode!=NoEnergy37;
        // Estimate the latest approaching urgent job for each shared station.
        int qEta[K],bEta[K],bMax[K];fill_n(qEta,K,-400);fill_n(bEta,K,-400);fill_n(bMax,K,-400);
        for(int h=0;h<n;h++){
            auto &v=s.R[h];int phase=v.p;if(!phase||phase>8)continue;
            int iq=v.left+4*(phase==1)+(phase<=2?v.g:0)-8*(phase==5);
            int ib=phase>=6?v.left-11*(phase==8):iq+8+v.l;
            if(D[v.job].rush){
                if(phase<=4)qEta[v.q]=max(qEta[v.q],iq);
                if(phase<=7)bEta[v.b]=max(bEta[v.b],ib);
            }
            if(phase<=7)bMax[v.b]=max(bMax[v.b],ib);
        }
        bool used[N]={};for(int a=0;a<X.m;a++)used[X.edge[a].v]=true;
        int ix[4],qtime[4],btime[4],done=0;
        int pause=fault&&s.clock>=72&&s.clock<112?112-s.clock:0;
        for(int urgent=1;urgent>=0;urgent--)for(int i=0;i<X.m;i++){
            auto &e=X.edge[i];auto&o=D[e.j];if(o.rush!=urgent)continue;
            auto&w=z.price[e.j];
            if(urgent&&rushGuard){
                int bv=e.v,best=2000000000;
                for(int v=0;v<n;v++){
                    if(s.R[v].p||(used[v]&&v!=e.v))continue;
                    int c=1000*M.f[o.slot][v]+M.proxy[s.cap/8-1][o.slot][v];
                    if(c<best){best=c;bv=v;}
                }
                used[e.v]=false;e.v=bv;used[e.v]=true;
            }
            int start=M.f[o.slot][e.v]+4;
            bool last=!urgent&&J-s.issued<=48;
            int home=w.home+z.adjust[3]+r[8]+urgent*(r[15]+x[14])+x[8]+last*(r[20]+x[9]);
            if(!urgent&&J-s.issued<=32)home+=cut[2];
            int over=w.eta+z.adjust[4]+(urgent?ucoeff:coeff)[4]+r[7]+urgent*(r[23]+x[15])+last*r[21]+x[10];
            int legCost=1000+last*coeff[5],scale=20+11*urgent;
            // Direct service pricing, preserving the legacy lookup when the new channels are zero.
            if(current){
                if(urgent)over+=z.adjust[14];
                else home+=z.adjust[15];
            }
            bool slack=save && !urgent && !last;
            if(slack)over-=130;
            int queuePrice=max(0,w.coarse-45*slack);
            bool bounded=over+min(0,z.adjust[13])>=urgent*r[9]&&legCost>=0;
            int best=2000000000;
            for(int b=0;b<s.cap;b++){
                int travel=20*home*M.back[b][e.v];
                const auto *timeline=z.b[b]?z.btab[b]:emptyRow;
                if(bounded && travel+scale*(legCost*M.shortest[s.cap/8-1][o.slot][b]+11*queuePrice*z.b[b])>=best)continue;
                for(int q=0;q<s.cap;q++){
                    int leg=M.g[o.slot][q]+M.leg[q][b];
                    int score=travel+scale*(legCost*leg+queuePrice*(8*z.q[q]+11*z.b[b]))+20*w.drain*(1+max(q,b));
                    if(bounded && score>=best)continue;
                    int aq=start+M.g[o.slot][q],ab=start+leg+8;assert(ab<256);
                    int delay=over*((z.q[q]?z.qtab[q][aq]:0)+timeline[ab])+1000*(b<6?max(0,pause-ab):0);
                    if(current&&z.adjust[13]){
                        int prior=(z.q[q]?z.qtab[q][aq]:0)+timeline[ab];
                        delay+=z.adjust[13]*max(0,prior-5);
                    }
                    if(urgent&&r[9])delay-=r[9]*((z.q[q]?z.behindQ[q][aq]:0)+(z.b[b]?z.behindB[b][ab]:0));

                    if(!urgent){
                        if(rushGuard)delay+=600*(max(0,9-abs(aq-qEta[q]))+max(0,14-abs(ab-bEta[b])));
                        if(save)delay+=125*max(0,ab+M.back[b][e.v]+s.clock-206);
                    }
                    if(!urgent && z.b[b]>=4 && J-s.issued<=88)delay+=80*max(0,18-abs(ab-bMax[b]))*(z.b[b]-3);
                    score+=delay*scale;
                    if(score>=best)continue;
                    for(int j=0;j<done;j++){
                        auto&y=X.edge[ix[j]];
                        if(y.q==q)score+=20*w.same*max(0,8-abs(aq-qtime[j]));
                        if(y.b==b)score+=20*w.same*max(0,11-abs(ab-btime[j]));
                    }
                    if(score<best){best=score;e.q=q;e.b=b;qtime[done]=aq;btime[done]=ab;}
                }
            }
            if(urgent){qEta[e.q]=qtime[done];bEta[e.b]=btime[done];}
            ix[done++]=i;
        }
    }

    // Budgeted continuation. The default goes first so a truncated trial can
    // fall back to the original plan without using an incomplete score.
    bool decide(State &s,const Plan& a,const Plan& b,int &cost) {
        assert(s.clock>=112 && D.back().release<=s.clock && s.reviews<=2);
        int idx=s.reviews+1, left=budget-s.steps;
        bool hit=cache && cache->matches(s,b,n),extra=idx==3;
        if(extra){
            left=min(left,ledger.saved);
            // The stored default consumes zero new steps. Only the replaced branch
            // must fit the external step ceiling. Keep the V36 credit test.
            if(!hit||ledger.saved<cache->terminal.clock-s.clock)return false;
        }
        if(left<=0 || ledger.branches+2-hit>4){ledger.halt=1;return false;}
        int points=3-idx;
        if(!hit){
            cache=make_unique<Forecast>();
            bool ok=rollout(s,b,*cache,points,left);
            cost=cache->terminal.clock-s.clock;
            left-=cost;
            if(!ok || !left){ledger.halt=1;return false;}
        }else{
            ledger.hits++;
            cache->pos++;
            if(idx==2)ledger.saved=cache->terminal.clock-s.clock;
        }
        auto alt=make_unique<Forecast>();
        bool ok=rollout(s,a,*alt,points,left);
        int spent=alt->terminal.clock-s.clock;
        cost+=spent;
        if(extra){
            ledger.attempt=1; ledger.spent=spent; ledger.timeout=!ok;
            if(mode==Carry36||mode==FixedCap37)ledger.cap=5;
        }
        if(!ok){ledger.halt=1;return false;}
        bool take=six(score(alt->terminal),score(cache->terminal));
        if(extra){
            auto c=diff(cache->terminal,alt->terminal,D);
            ledger.safe=take;ledger.early=c.sumEarly;ledger.late=c.sumLate;
            ledger.rush=c.lateRush;ledger.worst=c.worst;
            ledger.finish=cache->terminal.finish-alt->terminal.finish;
            if(ledger.cap<0){
                ledger.cap=min(12,2*max(0,ledger.finish)+c.sumEarly/8);
                take=take&&c.sumLate<=c.sumEarly;
            }
            take=take && !c.lateRush && c.worst<=ledger.cap;
            ledger.accept=take;
        }
        if(take)cache=move(alt);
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
                    bool check=!branch && !ledger.halt && eligible && (s.reviews<2 ||
                        (s.reviews==2 && cache && ledger.saved>0));
                    if(!pair||check)plan37(s,z,A);
                    if(pair)plan37(s,z,B);
                    if(branch && eligible && int(branch->checks.size())<points)
                        branch->checks.push_back({s,B});
                    bool useB=pair;
                    if(check){
                        int cost=0;
                        bool take=decide(s,A,B,cost);
                        if(cost){s.reviews++;s.steps+=cost;s.overrides+=take;}
                        useB=!take;
                    }
                    if(!branch && !s.eligible && eligible){for(int j=0;j<J;j++)if(D[j].rush){ledger.waitingRush+=!s.jobs[j];ledger.activeRush+=s.jobs[j]<=0 || s.jobs[j]>s.clock;}}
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
        if(mode==Mode::Fixed35){Engine::run(s);ledger.branches=2*s.reviews;}
        else if(!advance(s,nullptr,0,4000))throw runtime_error("Unfinished episode");
        assert(s.issued==J && s.packed==J && s.pairs==s.swaps+s.overrides && s.reviews<=3);
        assert(ledger.branches<=4 && ledger.spent<=ledger.saved && s.steps<=budget);
        return {s,ledger};
    }
};

constexpr const char* fields="finish vehicleJ facilityJ rush p95 p99 maximum reviews steps branches attempt accept timeout cap early late lateRush worst sumLate sumEarly gEarly gLate gLateRush gWorst gSumLate gSumEarly candEarly candLate candWorst candRush candFinish candSix";
const string names="fgahetmb";
void header(ostream &out,int rounds) {
    out<<"seed,fleet,layout,pulse";
    for(char p:names){
        istringstream f(fields);string v;
        while(f>>v)out<<','<<p<<'_'<<v;
    }
    if(rounds) for(char p:names)out<<','<<p<<"_ns";
    out<<'\n';
}
void record(ostream &o,const Output &y,const Output *base,const Engine &e) {
    const auto &s=y.end;
    auto a=e.score(s);
    const auto &l=y.budget;
    o<<','<<s.finish<<','<<s.veh<<','<<s.fac<<','<<a.rush<<','<<a.p95<<','<<a.p99<<','<<a.maximum
     <<','<<s.reviews<<','<<s.steps<<','<<l.branches<<','<<l.attempt<<','<<l.accept<<','<<l.timeout<<','<<l.cap;
    for(int i=0;i<2;i++){
        auto d=diff(base[i].end,s,e.D);
        o<<','<<d.early<<','<<d.late<<','<<d.lateRush<<','<<d.worst<<','<<d.sumLate<<','<<d.sumEarly;
    }
    o<<','<<l.early<<','<<l.late<<','<<l.worst<<','<<l.rush<<','<<l.finish<<','<<l.safe;
}
string runOne(const Job &job,int rounds, string &extra){
    ostringstream out;out<<setprecision(16);
    out<<job.seed<<','<<job.n<<','<<job.layout<<','<<job.stress;
    Output y[8];long long ns[8]={};
    // The optional stress replay is a separate offline run. Only it receives
    // a measured step cap from the two independent reference episodes.
    int limit=800;
    for(int r=0;r<=rounds;r++){
        for(int j=0;j<8;j++){
            int i=r?(job.id+(r-1)/2+((r%2)?j:7-j))%8:j;
            if(!r && i==7)limit=min(y[0].end.steps,y[1].end.steps);
            auto start=chrono::steady_clock::now();
            auto v=Policy(job,Mode(i),i==7?limit:800).execute();
            auto dt=chrono::duration_cast<chrono::nanoseconds>(chrono::steady_clock::now()-start).count();
            if(r){
                ns[i]+=dt;
                assert(samePlant(y[i].end,v.end,job.n)&&y[i].end.steps==v.end.steps);
            }else y[i]=v;
        }
    }
    Engine e(job,nullptr);
    for(int i=0;i<8;i++)record(out,y[i],y,e);
    assert(y[7].end.steps<=limit);
    if(y[6].end.steps<=limit)assert(samePlant(y[6].end,y[7].end,job.n));
    for(int i:{1,5}){
        const auto &a=y[i],&b=y[i+1];
        assert(a.end.steps==b.end.steps && a.budget.branches==b.budget.branches);
        if(a.budget.accept==b.budget.accept)assert(samePlant(a.end,b.end,job.n));
    }
    ostringstream audit;
    audit<<job.seed<<','<<job.layout<<','<<job.stress;
    int urgent=0;for(auto&v:e.D)urgent+=v.rush;
    audit<<','<<urgent;
    for(int i:{1,6})audit<<','<<y[i].end.eligible<<','<<y[i].budget.waitingRush<<','<<y[i].budget.activeRush;
    audit<<','<<y[6].end.wait<<','<<y[1].end.wait<<','<<y[7].budget.halt;
    extra=audit.str();
    if(rounds)for(auto v:ns)out<<','<<v;
    return out.str();
}
} // namespace revision

int main(int argc,char**argv){
    using namespace revision;
    if(argc!=6)throw runtime_error("engine37 ROOT REQUESTS OUTPUT ROUNDS DIAGNOSTICS");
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
    ofstream out(argv[3]),diag(argv[5]);if(!out||!diag)throw runtime_error("Output");
    header(out,rounds);
    diag<<"seed,layout,pulse,urgent,g_eligible,g_pending,g_unfinished,m_eligible,m_pending,m_unfinished,m_wait,g_wait,b_halt\n";
    const int batch=384;
    for(int j=0;j<int(jobs.size());j+=batch){
        int m=min(batch,int(jobs.size())-j);
        vector<string> lines(m),extra(m);
        #pragma omp parallel for schedule(dynamic,4)
        for(int i=0;i<m;i++)lines[i]=runOne(jobs[i+j],rounds,extra[i]);
        for(int i=0;i<m;i++){out<<lines[i]<<'\n';diag<<extra[i]<<'\n';}
        out.flush();diag.flush();if(!out||!diag)throw runtime_error("CSV write");
        if(j%(batch*16)==0)cerr<<j+m<<" / "<<jobs.size()<<endl;
    }
}
