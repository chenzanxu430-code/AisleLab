// Batch accelerator for full-episode training and matched service replay.
// Build with C++17, floating point contraction disabled. See METHODS.md.
#include <algorithm>
#include <cstdint>
#include <charconv>
#include <array>
#include <filesystem>
#include <cassert>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>
#include <numeric>
#include <stdexcept>
using namespace std;
constexpr int J=192,N=128,K=24;
constexpr int cachedWeight[2]={675,420};
struct Map {
    int quote[2][3][73][N];
    int f[73][N],g[73][K],leg[K][K],back[K][N];
    int complete[3][73],geo[2][3],minG[3][73],sector[3][73],shortest[3][73][K],proxy[3][73][N];
    void prepare(){
        for(int part:{0,1}){
            int n=part?128:32;
            for(int h=0;h<73;h++){
                geo[part][0]+=*min_element(f[h],f[h]+n);
                geo[part][1]+=*min_element(g[h],g[h]+K);
            }
            for(auto& row:back)geo[part][2]+=accumulate(row,row+n,0);
        }
        for(int h=0;h<73;h++)for(int u=0;u<3;u++){
            int k=(u+1)*8;
            sector[u][h]=int(min_element(g[h],g[h]+k)-g[h]);
            minG[u][h]=g[h][sector[u][h]];
            for(int b=0;b<k;b++){
                int dist=999;
                for(int q=0;q<k;q++)dist=min(dist,g[h][q]+leg[q][b]);
                shortest[u][h][b]=dist;
            }
            complete[u][h]=*min_element(shortest[u][h],shortest[u][h]+k);
            // Predicted paid return via the best QC and packing combination.
            for(int v=0;v<N;v++){
                int dist=999;
                for(int b=0;b<k;b++)dist=min(dist,2*(shortest[u][h][b]-minG[u][h]-6)+back[b][v]);
                proxy[u][h][v]=dist;
                for(int part=0;part<=1;part++){
                    int start=back[sector[u][h]][v];
                    int d=(dist-start)*cachedWeight[part];
                    quote[part][u][h][v]=start+(d+(d<0?-500:500))/1000;
                }
            }
        }
    }};
Map maps[8];int draw[91];
struct Order{int release,slot,kg,rush;};
using Day=array<Order,J>;
unordered_map<int,Day> demand;
struct Model {double v[359];};
struct Price{int anchor,longjob,age,ret,slot,home,coarse,eta,same,drain;};
struct Head{
    int coeff[6],urgent[6],r[24];
    Price table[1458];
};
Head router[2][9];
struct Robot{int p=0,left=0,job=-1,q=-1,b=-1,soc=0,g=0,l=0,w=0;};
struct State{
    int clock=0,cap=8,next=0,issued=0,packed=0,finish=0,wait=0,minSOC=648000;
    int veh=0,fac=0,paused=0,pairs=0,swaps=0,reviews=0,work=0,eligible=0,steps=0,overrides=0;
    Robot R[N];
    int jobs[J]={};
};
struct Score{double rate,wh,rush,p95,utility,p99=0,maximum=0;};
struct Cmd {int v,j,q,b;};
struct Plan{int m=0;Cmd edge[4];};
struct Trace {int tick,cap,v,j,q,b,flag,selected,extra;};
struct Cost{int v[16][16];};
void solve(Cost &a,int rows,int cols,int *ans,bool reduce=false){
    if(rows==1){
        ans[0]=int(min_element(a.v[0],a.v[0]+cols)-a.v[0]);return;
    }
    if(reduce && rows==cols){
        int low[16];copy_n(a.v[0],cols,low);
        for(int i=1;i<rows;i++)for(int j=0;j<cols;j++)low[j]=min(low[j],a.v[i][j]);
        for(int i=0;i<rows;i++)for(int j=0;j<cols;j++)a.v[i][j]-=low[j];
    }
    long long u[17]={},v[17]={};int owner[17]={},prev[17];
    for(int i=1;i<=rows;i++){
        owner[0]=i;int at=0;
        unsigned open=(2u<<cols)-2,used=0;
        long long slack[17],entered[17],distance=0;
        fill_n(slack+1,cols,100000000000LL);
        while(owner[at]){
            used|=1u<<at;open&=~(1u<<at);entered[at]=distance;
            int r=owner[at],dest=0;
            long long best=100000000000LL,offset=distance-u[r];
            for(unsigned bits=open;bits;bits&=bits-1){
                int j=__builtin_ctz(bits);
                long long alt=a.v[r-1][j-1]+offset-v[j];
                if(alt<slack[j]){slack[j]=alt;prev[j]=at;}
                if(slack[j]<best || (reduce && slack[j]==best && owner[dest] && !owner[j])){
                    best=slack[j];dest=j;
                }
            }
            distance=best;at=dest;
        }
        for(unsigned bits=used;bits;bits&=bits-1){
            int j=__builtin_ctz(bits);long long step=distance-entered[j];
            u[owner[j]]+=step;v[j]-=step;
        }
        while(at){int last=prev[at];owner[at]=owner[last];at=last;}
    }
    for(int j=1;j<=cols;j++)if(owner[j])ans[owner[j]-1]=j-1;
}
struct Job{int id,n,seed,layout;string method;int stress;Model model;};
unordered_map<int,int> disruptions;
struct Engine{
    const Job &job;const Map &M;Day D;int n;bool fault,review;
    int surge[J]={},nearest[73]={},x[18]={};
    int tailRule[4]={};
    int histogram[9][2]={};
    bool adaptive=false,neural=true,noGate=false,noLive,noGeo,hard,price34,tail34;
    int cut[4]={},guard[4]={};bool current,bias,stat;
    vector<Trace>*trace;
    static int mix(int a,int b,int k){int d=(b-a)*k;return a+(d+(d<0?-500:500))/1000;}
    Engine(const Job&j,vector<Trace>*audit):job(j),M(maps[j.layout-1]),D(demand.at(j.seed)),n(j.n),fault(j.seed>=972001?disruptions.at(j.seed):j.seed%2),
        review(j.method=="Fixed34"||j.method=="Fixed35"),trace(audit){
        current=j.method.find("35")!=string::npos;
        hard=j.method=="Hard34"||j.method=="Hard35";
        bias=j.method=="Bias35";stat=j.method=="Static35";
        noLive=false;noGeo=false;
        price34=!hard && j.method!="NoPrice35";tail34=true;
        if(current)for(int i=0;i<4;i++)guard[i]=int(round(j.model.v[355+i]*1000));
        for(int i=0;i<18;i++)x[i]=int(round(j.model.v[168+i]*1000));
        for(int i=0;i<73;i++)nearest[i]=*min_element(M.f[i],M.f[i]+n);
        for(int i=0;i<4;i++){
            tailRule[i]=int(round(j.model.v[(tail34?231:227)+i]*1000));
            if(tail34)cut[i]=int(round(j.model.v[235+i]*1000));
        }
        if(j.stress)for(auto &o:D)if(o.release>=8 && o.release<52)o.release=52;
        for(int i=0;i<J;i++)surge[i]=(i&&D[i].release==D[i-1].release)?surge[i-1]+1:1;
    }
    void compile(){
        auto part=n==128;auto *w=job.model.v;
        for(int k=0;k<=8;k++){
            auto &z=router[part][k];
            for(int i=0;i<24;i++)z.r[i]=int(round(round(w[144+i]*1000)*k/8.));
            for(int i=0;i<6;i++){
                int a=int(round(w[66+i]*1000)),b=int(round(w[138+i]*1000));
                z.coeff[i]=mix(a,b,z.r[0]);z.urgent[i]=mix(a,b,z.r[1]);
            }
            for(int i=0;i<1458;i++){
                int u=i%2;double a=(i/2%9)/8.,b=(i/18%9)/8.,c=(i/162)/8.;
                Price v=predict(u,a,b,c),y=predict(u,a,b,c,72);
                for(auto col:{&Price::anchor,&Price::longjob,&Price::age,&Price::ret,&Price::slot,
                              &Price::home,&Price::coarse,&Price::eta,&Price::same,&Price::drain})
                    v.*col=mix(v.*col,y.*col,z.r[u]);
                z.table[i]=v;
            }
        }
    }
    int route(const State&s,const int*pending,int count,int avail,int *q)const{
        if(hard)return (n==32 && M.geo[0][0]<73*12)?0:8;
        int u=0;for(int i=0;i<count;i++)u+=D[pending[i]].rush;
        const int* g=M.geo[n==128];
        double f[8]={(g[0]/73.-11)/4,(g[1]/73.-11)/2,(g[2]/(24.*n)-38)/5,
            min(count,128)/64.-1,min(avail,16)/8.-1,min(u,8)/4.-1,
            min(192-s.issued,96)/48.-1,min(s.clock-D[pending[0]].release,96)/48.-1};
        if(noGeo)fill(f,f+3,0.);
        if(noLive)fill(f+3,f+8,0.);
        const double *w=job.model.v+186;
        double y=w[40];
        for(int h=0;h<4;h++){
            double y0=w[9*h+8];
            for(int d=0;d<8;d++)y0+=f[d]*w[9*h+d];
            y+=w[36+h]*tanh(y0);
        }
        if(price34){
            const double *a=job.model.v+239;
            if(!noLive){
                f[3]=min(count,48)/24.-1;
                f[6]=min(J-s.issued,40)/20.-1;
                f[7]=min(s.clock-D[pending[0]].release,220)/110.-1;
            }
            // The upstream expert remains live for both lower-layer interventions.
            if(bias)fill(f,f+8,0.);
            if(stat)fill(f+3,f+8,0.);
            double h[4];
            for(int i=0;i<4;i++){
                double sum=a[9*i+8];
                for(int j=0;j<8;j++)sum+=f[j]*a[9*i+j];
                h[i]=tanh(sum);
            }
            const int span[]={480,520,1150,720,740,1900,850,490,560,600,300,70,1050,1800,1500,490};
            for(int i=0;i<(current?16:12);i++){
                const double *b=a+36+5*i;
                double val=b[4];for(int j=0;j<4;j++)val+=b[j]*h[j];
                q[i]=int(round(span[i]*clamp(val,-1.,1.)));
            }
        }
        return int(round(4+4*tanh(y)));
    }
    Score score(const State&s)const{
        assert(s.packed==J && s.clock>=s.finish);
        int lag[J],count=0,total=0;
        for(int i=0;i<J;i++){
            int d=s.jobs[i]-D[i].release;assert(d>=31);
            if(D[i].rush)total+=d;else lag[count++]=d;
        }
        assert(count && count<J);sort(lag,lag+count);
        Score a{19200./s.finish,(s.veh/.9+s.fac)/3600/J,total/double(J-count),double(lag[(95*count+99)/100-1]),0};
        a.p99=lag[(99*count+99)/100-1];a.maximum=lag[count-1];
        a.utility=a.rate-26*(a.wh-8.4)-1.3*(a.rush-66)-.48*(a.p95-175);
        return a;
    }
    // State-dependent prices are quantized to 1/1000 to keep both solvers deterministic.
    Price predict(double rush,double tail,double crowd,double wave,int offset=0)const{
        const double* w=job.model.v+offset;
        double x[4]={rush,tail,crowd,wave},h[4];
        for(int r=0;r<4;r++){
            double a=0;for(int j=0;j<4;j++)a+=x[j]*w[10+4*r+j];
            h[r]=tanh(a);
        }
        int z[10];
        const int center[10]={450,250,120,500,800,550,320,900,1250,40};
        const int half[10]={450,1250,120,500,780,550,320,880,1250,40};
        for(int r=0;r<10;r++){
            double a=w[r];for(int j=0;j<4;j++)a+=h[j]*w[26+4*r+j];
            z[r]=int(round(center[r]+half[r]*tanh(a)));
        }
        return {z[0],z[1],z[2],z[3],z[4],z[5],z[6],z[7],z[8],z[9]};
    }
    static constexpr uint16_t emptyRow[256]={};
    struct Menus{
        int q[K]={},b[K]={},hard[J],sector[J];
        uint16_t data[K*4][256];
        uint16_t *qtab[K],*btab[K],*behindQ[K],*behindB[K];
        Price price[J];
        int adjust[16]={};
        const Head *head;
    };
    static void mark(uint16_t* tab,int t,int duration){
        assert(t>=-11&&t+duration<256);
        for(int j=max(0,t-duration+1);j<t+duration;j++)tab[j]+=duration-abs(j-t);
    }
    void menu(const State&s,Menus& z,int *pending,int count)const{
        bool hybrid=false;
        if(z.head->r[9])for(int h=0;h<count;h++)if(D[pending[h]].rush){hybrid=true;break;}
        // Allocate and clear a station timeline only on the first reservation.
        int freeRow=0;
        auto prepare=[&](){auto p=z.data[freeRow++];fill_n(p,256,0);return p;};
        int queued=0,active=0;
        for(int i=0;i<n;i++){
            const auto &r=s.R[i];int p=r.p;if(!p || p>8)continue;
            active++;queued+=p==4||p==7;
            int aq=r.left+4*(p==1)+(p<=2?r.g:0)-8*(p==5);
            int ab=p>=6?r.left-11*(p==8):aq+8+r.l;
            if(p<=5&&r.q<s.cap){
                if(!z.q[r.q]++){z.qtab[r.q]=prepare();if(hybrid)z.behindQ[r.q]=prepare();}
                mark(z.qtab[r.q],aq,8);
            }
            if(r.b<s.cap){
                if(!z.b[r.b]++){z.btab[r.b]=prepare();if(hybrid)z.behindB[r.b]=prepare();}
                mark(z.btab[r.b],ab,11);
            }
            // Only intervals starting strictly later than the prospective
            // rush arrival can have a discounted collision penalty.
            if(hybrid){
                if(p<=5&&r.q<s.cap)for(int a=max(0,aq-7);a<aq;a++)z.behindQ[r.q][a]+=8-(aq-a);
                if(r.b<s.cap)for(int a=max(0,ab-10);a<ab;a++)z.behindB[r.b][a]+=11-(ab-a);
            }

        }
        int recent=0,peak=0;
        int last=int(upper_bound(D.begin(),D.end(),s.clock,[](int t,const Order&o){return t<o.release;})-D.begin())-1;
        for(int i=last;i>=0&&D[i].release>s.clock-84;i-=surge[i]){
            peak=max(peak,surge[i]);
            if(D[i].release>s.clock-8)recent+=surge[i];
        }
        double tail=D.back().release<=s.clock?max(0.,1.-count/48.):0.;
        double burst=min(1.,recent/32.);

        double gate=1.-clamp((peak-32)/64.,0.,1.)*(n==128 ? .9375 : .5);
        int base=162*int(round(burst*8))+2*int(round(tail*8)),u=s.cap/8-1;
        for(int h=0;h<count;h++){
            int j=pending[h];auto&o=D[j];int a=M.sector[u][o.slot];
            z.hard[j]=M.minG[u][o.slot];z.sector[j]=a;
            double crowd=min(1.,(z.q[a]+z.b[a])/12.+queued/32.+.25*active/n);
            int t=base+18*int(round(8*crowd*gate))+o.rush;
            z.price[j]=z.head->table[t];
            auto &w=z.price[j];
            w.slot=max(0,w.slot+x[17]+z.adjust[9]);
            w.anchor=max(0,w.anchor+z.adjust[7]);
            w.ret+=z.adjust[8];
            w.coarse=max(0,w.coarse+z.adjust[10]);w.drain=max(0,w.drain+z.adjust[11]);
        }
    }
    int retCost(int f,int ret,const Price&w,int rush)const{
        return f*1000+(max(0,w.ret+x[7])*ret*(rush?15:100)+50)/100;
    }
    static int readiness(const Robot&v){
        int h=v.p;
        if(h==10)return (648000-v.soc+2159)/2160;
        return v.left+4*(h==1)+(h>=1&&h<=2?v.g:0)+8*(h>=1&&h<=4)
                     +(h>=1&&h<=5?v.l:0)+11*(h>=1&&h<=7)+(h>=1&&h<=8?v.w:0);
    }
    void match(const State&s,const Menus&z,int* pending,int count,int *idle,int avail,Plan&A,Plan&B)const{
        const int *coeff=z.head->coeff,*ucoeff=z.head->urgent,*r=z.head->r;
        bool hybrid=neural||!adaptive;
        // Resolve immutable location rows once per batch and location.
        const int *paid[73]={};
        int scratch[73][N];
        int plane=s.cap/8-1;
        auto back=[&](int j,int v){return paid[D[j].slot][v];};
        int t=s.clock,m=min({count,avail,4}),p=min(count,16);A.m=B.m=m;
        int add[J]={},ret[N]={},shift[J]={};
        int soon[N]={},id[N],num=0,local[73]={},saving[73]={};
        if(hybrid)for(int v=0;v<n;v++)if(s.R[v].p){
            soon[v]=readiness(s.R[v]);if(soon[v]<72)id[num++]=v;
        }
        {
            // Minima on repeated locations are identical for all visible jobs.
            fill_n(ret,n,1000);
            for(int i=0;i<count;i++){
                int j=pending[i],slot=D[j].slot;
                if(paid[slot])continue;
                const int *old=M.back[z.sector[j]];
                if(!neural)paid[slot]=old;
                else if(x[16]==cachedWeight[n==128])paid[slot]=M.quote[n==128][plane][slot];
                else{
                    for(int v=0;v<n;v++)scratch[slot][v]=mix(old[v],M.proxy[plane][slot][v],x[16]);
                    paid[slot]=scratch[slot];
                }
                int best=1000;
                for(int y=0;y<avail;y++){
                    int v=idle[y],f=M.f[slot][v];
                    best=min(best,f);ret[v]=min(ret[v],f);
                }
                local[slot]=best;
                if(hybrid){
                    int ready=best;
                    for(int k=0;k<num;k++){
                        int v=id[k];if(soon[v]<ready)ready=min(ready,soon[v]+M.f[slot][v]);
                    }
                    saving[slot]=best-ready;
                }
            }
            for(int y=0;y<avail;y++)ret[idle[y]]*=coeff[0];
            for(int i=0;i<count;i++){
                int j=pending[i],slot=D[j].slot,best=local[slot];
                const auto &o=D[j];
                add[j]=o.rush?ucoeff[3]*(best+z.hard[j]):best*(coeff[1]+(count<=48?coeff[2]:0));
                if(hybrid){
                    // A nearby busy robot may return before the nearest idle
                    // one can reach this job. Service queues are not forecast.
                    int excess=saving[slot];
                    int age=t-o.release,hard=z.hard[j];
                    shift[j]=-r[2]*excess;
                    if(!o.rush){
                        shift[j]+=r[16]*nearest[o.slot];
                        if(t>=D.back().release && count<=48)
                            shift[j]+=r[17]*best+r[18]*hard-r[19]*excess;
                        shift[j]+=r[3]*best+r[4]*hard+r[5]*age+r[6]*max(0,age+hard+best-155);
                    }else{
                        shift[j]+=r[22]*nearest[o.slot]+r[10]*20+r[11]*best+r[12]*hard-r[13]*excess+r[14]*min(age,60);
                    }
                    if(neural){
                        if(o.rush)shift[j]+=x[11]*20-x[12]*excess+x[13]*best;
                        else shift[j]+=x[0]*best+x[1]*nearest[o.slot]+x[2]*hard+x[3]*age-
                            x[6]*excess+(count<=48&&t>=D.back().release?x[4]*best+x[5]*hard:0);
                    }
                    if(o.rush)shift[j]+=z.adjust[6]*best-z.adjust[5]*excess;
                    else {
                        shift[j]+=z.adjust[0]*best+z.adjust[1]*nearest[o.slot]-z.adjust[2]*excess;
                        if(t>=D.back().release && count<=40)shift[j]+=cut[3]*age;
                        shift[j]+=z.adjust[12]*(best+M.complete[plane][slot]);
                        if(guard[3] && J-s.issued<=48)
                            shift[j]+=guard[3]*(best+M.complete[plane][slot]);
                    }
                    add[j]+=shift[j];
                }
            }
        }
        int agents[4],pool[16];bool taken[N]={},seen[J]={};
        // Monotone removal: a row winner remains minimal until its order
        // is taken. Idle IDs and order IDs stay in the original tie order.
        if(avail==1){
            int v=idle[0],best=1000000000,pick=-1;
            for(int i=0;i<count;i++){
                int j=pending[i];const auto&o=D[j];const auto&w=z.price[j];
                int c=1000*M.f[o.slot][v]+w.anchor*paid[o.slot][v]-add[j]-70000*o.rush-w.age*(t-o.release)-w.longjob*z.hard[j];
                if(c<best){best=c;pick=j;}
            }
            taken[v]=true;seen[pick]=true;agents[0]=v;pool[0]=pick;
        }else{
        struct Bid{const int *f,*back;int anchor,offset;};
        Bid bid[J];int winner[N],cost[N];
        for(int i=0;i<count;i++){
            int j=pending[i];const auto &o=D[j];auto&w=z.price[j];
            bid[i]={M.f[o.slot],paid[o.slot],w.anchor,-add[j]-70000*o.rush-w.age*(t-o.release)-w.longjob*z.hard[j]};
        }
        for(int r=0;r<m;r++){
            int best=1000000000,bv=-1,bj=-1;
            for(int y=0;y<avail;y++){
                int v=idle[y];if(taken[v])continue;
                if(!r || seen[winner[v]]){
                    int c=1000000000,order=-1;
                    for(int i=0;i<count;i++){
                        int j=pending[i];if(seen[j])continue;
                        const auto& b=bid[i];
                        int value=1000*b.f[v]+b.anchor*b.back[v]+b.offset;
                        if(value<c){c=value;order=j;}
                    }
                    cost[v]=c-ret[v];winner[v]=order;
                }
                if(cost[v]<best){best=cost[v];bv=v;bj=winner[v];}
            }
            taken[bv]=true;seen[bj]=true;agents[r]=bv;pool[r]=bj;
        }
        }
        pair<int,int> rank[J];int u=0;
        for(int i=0;i<count;i++){
            int j=pending[i];if(seen[j])continue;const auto&o=D[j];int f=10000;
            for(int a=0;a<m;a++)f=min(f,M.f[o.slot][agents[a]]);
            rank[u++]={1000*f-45000*o.rush-120*(t-o.release)-shift[j],j};
        }
        partial_sort(rank,rank+p-m,rank+u);
        for(int i=m;i<p;i++)pool[i]=rank[i-m].second;
        Cost mat;
        for(int r=0;r<m;r++)for(int h=0;h<p;h++){
            int j=pool[h],v=agents[r];const auto&o=D[j];auto&w=z.price[j];
            mat.v[r][h]=retCost(M.f[o.slot][v],back(j,v),w,o.rush)
                    -add[j]-w.longjob*z.hard[j]-w.age*(t-o.release)-68000*o.rush;
        }
        int cols[16];solve(mat,m,p,cols,true);
        for(int i=0;i<m;i++)A.edge[i]={agents[i],pool[cols[i]],0,0};
        B=A;
        if(p==m || D.back().release>t)return;
        pair<int,int> slots[N];int length=0;
        for(int v=0;v<n;v++)if(!taken[v]){
            int eta=readiness(s.R[v]);
            slots[length++]={eta,v};
        }
        partial_sort(slots,slots+p-m,slots+length);
        for(int i=m;i<p;i++)for(int h=0;h<p;h++){
            int j=pool[h],v=slots[i-m].second;const auto&o=D[j];auto&w=z.price[j];
            int later=max(1,slots[i-m].first)+M.f[o.slot][v],due=later+t-o.release+z.hard[j]+42;
            int c=retCost(later,back(j,v),w,o.rush)+360*max(0,due-155)+o.rush*1000*max(0,due-65);
            mat.v[i][h]=int((1LL*w.slot*c+500)/1000);
        }
        // Add a convex completion-time term to the existing square assignment.
        // ETA omits queuing and the constant service and belt durations.
        if(neural && count<=tailRule[0]){
            int u=s.cap/8-1;
            // Estimate the upper ordinary-order rank from the visible queue.
            // Ranks are taken on release times, never on future completions.
            int ordinary=0,ageRef=0,oldest=0;
            if(tail34)for(int h=0;h<count;h++){
                const auto&o=D[pending[h]];
                if(!o.rush){ageRef=s.clock-o.release;if(ordinary<2)oldest=ageRef;if(++ordinary==9)break;}
            }
            for(int i=0;i<p;i++){
                int v=i<m?agents[i]:slots[i-m].second;
                int eta=i<m?0:max(1,slots[i-m].first);
                for(int h=0;h<p;h++){
                    int j=pool[h],a=D[j].slot;
                    int span=eta+M.f[a][v]+M.complete[u][a];
                    int t=max(0,span-tailRule[2]);
                    if(tail34&&!D[j].rush){
                        int late=clamp(span+s.clock-D[j].release-ageRef-cut[1]+10,0,20);
                        mat.v[i][h]+=cut[0]*late;
                        // Later rows compete for a real dispatch capacity of four per two ticks.
                        // Penalize the upper tail, including values beyond the saturated P95 band.
                        if(guard[0]){
                            int start=max(eta,i<m?0:2*(1+(i-m)/4));
                            int over=clamp(span+start-eta+s.clock-D[j].release-oldest-guard[1],0,96);
                            mat.v[i][h]+=guard[0]*over*over;
                            if(i>=m)mat.v[i][h]+=guard[2]*span;
                        }
                    }
                    mat.v[i][h]+=tailRule[1]*t*t+tailRule[3]*(M.f[a][v]+back(j,v));
                }
            }
        }
        solve(mat,p,p,cols,true);
        for(int i=0;i<m;i++)B.edge[i].j=pool[cols[i]];
    }
    void stations(const State&s,const Menus&z,Plan&X)const{
        const int *coeff=z.head->coeff,*ucoeff=z.head->urgent,*r=z.head->r;
        int ix[4],qtime[4],btime[4],done=0;
        int pause=fault&&s.clock>=72&&s.clock<112?112-s.clock:0;
        for(int urgent=1;urgent>=0;urgent--)for(int i=0;i<X.m;i++){
            auto &e=X.edge[i];auto&o=D[e.j];if(o.rush!=urgent)continue;
            auto&w=z.price[e.j];int start=M.f[o.slot][e.v]+4;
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
            bool bounded=over+min(0,z.adjust[13])>=urgent*r[9]&&legCost>=0;
            int best=2000000000;
            for(int b=0;b<s.cap;b++){
                int travel=20*home*M.back[b][e.v];
                const auto *timeline=z.b[b]?z.btab[b]:emptyRow;
                if(bounded && travel+scale*(legCost*M.shortest[s.cap/8-1][o.slot][b]+11*w.coarse*z.b[b])>=best)continue;
                for(int q=0;q<s.cap;q++){
                    int leg=M.g[o.slot][q]+M.leg[q][b];
                    int score=travel+scale*(legCost*leg+w.coarse*(8*z.q[q]+11*z.b[b]))+20*w.drain*(1+max(q,b));
                    if(bounded && score>=best)continue;
                    int aq=start+M.g[o.slot][q],ab=start+leg+8;assert(ab<256);
                    int delay=over*((z.q[q]?z.qtab[q][aq]:0)+timeline[ab])+1000*(b<6?max(0,pause-ab):0);
                    if(current&&z.adjust[13]){
                        int prior=(z.q[q]?z.qtab[q][aq]:0)+timeline[ab];
                        delay+=z.adjust[13]*max(0,prior-5);
                    }
                    if(urgent&&r[9])delay-=r[9]*((z.q[q]?z.behindQ[q][aq]:0)+(z.b[b]?z.behindB[b][ab]:0));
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
            ix[done++]=i;
        }
    }
    void step(State&s,const Plan&x)const{
        int t=s.clock;
        for(int a=0;a<x.m;a++){
            auto&e=x.edge[a];auto&r=s.R[e.v];auto&o=D[e.j];
            assert(!r.p && !s.jobs[e.j] && o.release<=t && e.q<s.cap && e.b<s.cap);
            r={1,M.f[o.slot][e.v],e.j,e.q,e.b,r.soc,M.g[o.slot][e.q],M.leg[e.q][e.b],M.back[e.b][e.v]};
            s.jobs[e.j]=-1;s.issued++;
        }
        bool block=fault&&t>=72&&t<112;
        bool Q[K]={},B[K]={};int qwork=0,bwork=0,power=s.cap;
        for(int i=0;i<n;i++){
            auto &r=s.R[i];
            if(r.p==5){assert(!Q[r.q]);Q[r.q]=true;}
            if(r.p==8){assert(!B[r.b]);B[r.b]=true;}
        }
        if(block)fill_n(B,6,true);
        int belt=0;for(int done:s.jobs)belt+=done>t;
        for(int i=0;i<n;i++){
            Robot&r=s.R[i];
            if(r.p==0)continue;
            if(r.p==10){r.soc=min(648000,r.soc+2160);if(r.soc==648000)r.p=0;continue;}
            if(r.p==4&&!Q[r.q]){Q[r.q]=true;r.p=5;r.left=8;}
            if(r.p==7&&!B[r.b]){B[r.b]=true;r.p=8;r.left=11;}
            if(r.p<=8)power=max(power,r.b+1);
            if(r.p<=5)power=max(power,r.q+1);
            bool frozen=(r.p==3 && fault && t>=42&&t<50)||(r.p==8&&block&&r.b<6);
            bool wait=r.p==4||r.p==7||frozen;
            s.wait+=wait;s.paused+=frozen;
            qwork+=r.p==5;bwork+=r.p==8&&!frozen;
            int energy=64;
            if(r.p==1||r.p==9)energy=draw[0];
            if(!frozen&&(r.p==3||r.p==6))energy=draw[D[r.job].kg];
            s.veh+=energy;r.soc-=energy;s.minSOC=min(s.minSOC,r.soc);assert(r.soc>=64800);
            if(wait||--r.left)continue;
            switch(r.p){
            case 1:r.p=2;r.left=4;break;
            case 2:r.p=3;r.left=r.g;break;
            case 3:r.p=4;break;
            case 5:r.p=6;r.left=r.l;break;
            case 6:r.p=7;break;
            case 8:
                assert(s.jobs[r.job]==-1);s.jobs[r.job]=t+9;s.finish=t+9;s.packed++;
                r.p=9;r.left=r.w;break;
            case 9:r.p=r.soc<116640?10:0;break;
            default:throw runtime_error("service");
            }
        }
        s.fac+=72*power+320*qwork+720*bwork+140*belt;s.clock++;
    }
    bool done(const State&s)const{
        if(s.packed<J || s.finish>s.clock)return false;
        for(int i=0;i<n;i++)if(s.R[i].p && s.R[i].p<10)return false;
        return true;
    }
    void run(State&s,bool suffix=false){
        int start=s.clock;
        while(!done(s)){
            if(s.clock>=4000 || (suffix&&s.clock-start>=1799))throw runtime_error("step cap reached");
            Plan cmd;
            if(s.issued<J || s.clock%4==0){
                int idle[N],pending[J],m=0,p=0,pressure=0;
                for(int i=0;i<n;i++){auto&r=s.R[i];if(!r.p)idle[m++]=i;else pressure+=r.p<=8;}
                if(s.issued<J)for(int j=0;j<J&&D[j].release<=s.clock;j++)if(!s.jobs[j])pending[p++]=j;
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
                    if(!suffix){histogram[k][0]++;histogram[k][1]+=min({4,p,m});}
                    z.head=&router[n==128][k];menu(s,z,pending,p);
                    Plan A,B;match(s,z,pending,p,idle,m,A,B);
                    bool pair=false;for(int j=0;j<A.m;j++)pair|=A.edge[j].j!=B.edge[j].j;
                    bool eligible=pair&&s.clock>=112&&J-s.issued<=16;
                    bool check=review&&!suffix&&eligible&&s.reviews<2;
                    bool useB=pair;int extra=0;
                    if(!pair||check)stations(s,z,A);
                    if(pair)stations(s,z,B);
                    if(check){
                        assert(D.back().release<=s.clock);
                        State left=s,right=s;
                        step(left,A);step(right,B);run(left,true);run(right,true);
                        Score a=score(left),b=score(right);
                        bool accept=a.rate>=b.rate && a.wh<=b.wh && a.rush<=b.rush && a.p95<=b.p95 && a.utility>b.utility+1e-8;
                        if(current)accept=accept&&a.p99<=b.p99&&a.maximum<=b.maximum;
                        useB=!accept;extra=left.clock+right.clock-2*s.clock;
                        s.steps+=extra;s.work+=2*(J-s.issued);s.reviews++;s.overrides+=accept;
                    }
                    s.eligible+=eligible;s.pairs+=pair;s.swaps+=useB;
                    cmd=useB?B:A;
                    if(trace&&!suffix)for(int i=0;i<cmd.m;i++){
                        auto&e=cmd.edge[i];trace->push_back({s.clock,s.cap,e.v+1,e.j+1,e.q+1,e.b+1,pair+check,int(useB),extra});
                    }
                }
            }
            step(s,cmd);
        }
    }
    string process(){
        State s;
        for(int i=0;i<n;i++){
            auto&r=s.R[i];r.soc=i%17==5?93312:6480*(38+(i*37+23)%59);
            if(r.soc<116640)r.p=10;
            s.minSOC=min(s.minSOC,r.soc);
        }
        run(s);auto a=score(s);assert(s.issued==J && s.pairs==s.swaps+s.overrides && s.steps<=3600*s.reviews);
        ostringstream o;o<<setprecision(16)<<job.seed<<','<<n<<','<<fault<<','<<job.method<<",192,"<<s.clock+1<<','<<s.finish
          <<','<<a.rate<<','<<a.wh<<','<<a.rush<<','<<a.p95<<','<<a.utility<<','<<s.wait<<','<<s.minSOC/6480.
          <<','<<s.pairs<<','<<s.swaps<<','<<s.reviews<<','<<s.work<<','<<s.veh<<','<<s.fac<<','<<s.paused
          <<','<<s.overrides<<','<<job.layout<<",1,"<<s.eligible<<','<<s.steps<<','<<job.stress<<','<<a.p99<<','<<a.maximum;
        return o.str();
    }
};
void load(const string &root){
    ifstream f(root+"/native/maps35.txt");for(auto&v:draw)f>>v;
    for(auto&m:maps){
        for(auto &z:m.f)for(int&v:z)f>>v;
        for(auto &z:m.g)for(int&v:z)f>>v;
        for(auto &z:m.leg)for(int&v:z)f>>v;
        for(auto &z:m.back)for(int&v:z)f>>v;
        m.prepare();
    }
    if(!f)throw runtime_error("Missing map export");
    ifstream days(root+"/data/windows35.csv");string row;getline(days,row);
    while(getline(days,row))disruptions[stoi(row)]=stoi(row.substr(row.rfind(',')+1));
    for(auto name:{"holdout32.csv","holdout35.csv"}){
        if(string(name)=="holdout35.csv"&&disruptions.empty())continue;
        ifstream g(root+"/data/"+name);string line;getline(g,line);
        if(!g)throw runtime_error("Missing CSV");
        while(getline(g,line)){
            const char*cur=line.data(),*last=cur+line.size();
            auto next=[&](){long long val=0;auto z=from_chars(cur,last,val);
                if(z.ec!=errc())throw runtime_error("Invalid demand");cur=z.ptr+(z.ptr<last);return val;};
            int seed=next();next();int ix=next();next();int rel=next();long long sku=next();next();int kg=next(),rush=next();
            if(ix<1||ix>J||kg<10||kg>90||rush<0||rush>1||sku<0)throw runtime_error("Invalid demand values");
            demand[seed][ix-1]={rel,int(sku%73),kg,rush};
        }
    }
}
int main(int argc,char**argv){
    if(argc<4){cerr<<"usage: fast35 ROOT REQUESTS OUTPUT [TRACE or -] [HISTOGRAM]\n";return 1;}
    load(argv[1]);ifstream req(argv[2]);string line;vector<Job>jobs;
    bool compiled[2]={};bool tracing=argc>4&&string(argv[4])!="-";
    while(getline(req,line)){
        istringstream in(line);Job j;
        if(!(in>>j.id>>j.n>>j.seed>>j.layout>>j.method>>j.stress))throw runtime_error("request");
        int ref=-1;if(!(in>>ref)||ref>=int(jobs.size()))throw runtime_error("parameter key");
        if(ref>=0)j.model=jobs[ref].model;
        else for(auto &v:j.model.v)if(!(in>>v)||!isfinite(v)||abs(v)>6.)throw runtime_error("coefficient");
        static const vector<string> methods={"Neural34","Fixed34","Hard34","Neural35","Fixed35","Bias35","Static35","NoTail35","NoPrice35","Hard35"};
        if(find(methods.begin(),methods.end(),j.method)==methods.end())throw runtime_error("unknown method");
        if(!demand.count(j.seed) || (j.n!=32&&j.n!=128) || j.layout<1||j.layout>8)throw runtime_error("key");
        if(j.stress<0||j.stress>1||j.model.v[144]<0||j.model.v[144]>1||j.model.v[145]<0||j.model.v[145]>1)throw runtime_error("profile");
        if(!compiled[j.n==128]){Engine(j,nullptr).compile();compiled[j.n==128]=true;}
        jobs.push_back(j);
    }
    if(jobs.empty())throw runtime_error("no jobs");
    vector<string>results(jobs.size());vector<vector<Trace>> logs(jobs.size());
    vector<array<int,18>> hist(jobs.size());
    #pragma omp parallel for schedule(dynamic,4)
    for(int i=0;i<int(jobs.size());i++){
        Engine model(jobs[i],tracing?&logs[i]:nullptr);results[i]=model.process();
        for(int k=0;k<=8;k++)for(int t=0;t<2;t++)hist[i][2*k+t]=model.histogram[k][t];
    }
    ofstream out(argv[3]);out<<"seed,fleet,outages,method,jobs,samples,finish,rate,wh,rush,p95,utility,wait,minSOC,pairs,swaps,reviews,work,vehicleJ,facilityJ,paused,overrides,layout,retail,eligible,steps,pulse,p99,maximum\n";
    for(auto&v:results)out<<v<<'\n';
    if(!out)throw runtime_error("result write");
    if(argc>5){
        ofstream h(argv[5]);for(auto &a:hist){for(int u:a)h<<u<<" ";h<<"\n";}
    }
    if(tracing){
        ofstream t(argv[4]);t<<"request,tick,cap,robot,order,qc,pack,flag,useB,extra\n";
        for(int i=0;i<int(jobs.size());i++)for(auto &x:logs[i]){
            t<<jobs[i].id<<','<<x.tick<<','<<x.cap<<','<<x.v<<','<<x.j<<','<<x.q<<','<<x.b<<','<<x.flag<<','<<x.selected<<','<<x.extra<<'\n';
        }
        if(!t)throw runtime_error("log write");
    }
}





