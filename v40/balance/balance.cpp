// Reuse the dispatch code emitted from the official V40 script.
#include "policy.hpp"
using namespace revision;

struct Baseline {
    int carry[J],left[J],right[J],release[J],urgent[J];
};

string crossing(const State& s,const Baseline& base,int ticks){
    static_assert(J==192);
    string bits(48,'0');
    for(int n=0;n<48;n++){
        int code=0;
        for(int u=0;u<4;u++){
            int j=n*4+u;
            code|=(s.jobs[j]-base.carry[j]>ticks)<<u;
        }
        bits[47-n]="0123456789abcdef"[code];
    }
    return bits;
}

string measure(const Job& job,const Baseline& base){
    ostringstream out;
    Engine env(job,nullptr);
    for(int q=0;q<=4;q++){
        auto value=scaled(job,'f',q);
        const auto &s=value.end;
        assert(!s.steps && !s.reviews && !value.budget.branches);
        auto score=env.score(s);
        int rush=0;
        for(int j=0;j<J;j++){
            assert(base.release[j]==env.D[j].release && base.urgent[j]==env.D[j].rush);
            if(!q)assert(s.jobs[j]==base.left[j]);
            if(q==4)assert(s.jobs[j]==base.right[j]);
            if(env.D[j].rush)rush+=s.jobs[j]-env.D[j].release;
        }
        out<<job.seed<<','<<job.layout<<','<<job.stress<<','<<25*q<<','
           <<s.finish<<','<<s.veh<<','<<s.fac<<','<<rush<<','<<score.p95<<','<<score.p99
           <<','<<crossing(s,base,60)<<','<<crossing(s,base,120)<<'\n';
    }
    return out.str();
}

int main(int argc,char**argv){
    assert(argc==5);
    load(argv[1]);
    ifstream keys(argv[2]),ledger(argv[3]);ofstream file(argv[4]);
    assert(keys && ledger && file);
    Model weights;
    for(double&v:weights.v)if(!(keys>>v))throw runtime_error("Invalid model");
    string line;getline(ledger,line);
    if(!line.empty() && line.back()=='\r')line.pop_back();
    assert(line=="seed,layout,pulse,id,release,rush,g,h,v,c,a,b,d,e,f");
    vector<Job> jobs;vector<Baseline> refs;
    int seed,layout,pulse,keep;
    while(keys>>seed>>layout>>pulse>>keep){
        Baseline ref{};
        for(int i=0;i<J;i++){
            if(!getline(ledger,line))throw runtime_error("Incomplete ledger");
            int x[15]={},k=0;
            for(unsigned char c:line){
                if(c==','){if(++k==15)throw runtime_error("Extra field");}
                else if(c>='0' && c<='9')x[k]=10*x[k]+(c-'0');
                else if(c!='\r')throw runtime_error("Bad number");
            }
            assert(k==14 && x[0]==seed && x[1]==layout && x[2]==pulse && x[3]==i+1);
            ref.release[i]=x[4];ref.urgent[i]=x[5];ref.carry[i]=x[6];
            ref.left[i]=x[10];ref.right[i]=x[14];
        }
        if(!keep)continue;
        jobs.push_back({int(jobs.size()),128,seed,layout,"Fixed35",pulse,weights});
        refs.push_back(ref);
    }
    assert(!getline(ledger,line) && jobs.size()==36437);
    Engine(jobs.front(),nullptr).compile();
    file<<"seed,layout,pulse,percent,finish,vehicleJ,facilityJ,urgentSum,p95,p99,over120,over240\n";
    const int block=512;
    for(int start=0;start<int(jobs.size());start+=block){
        int n=min(block,int(jobs.size())-start);
        vector<string> data(n);
        #pragma omp parallel for schedule(dynamic,2)
        for(int i=0;i<n;i++)data[i]=measure(jobs[start+i],refs[start+i]);
        for(auto&row:data)file<<row;
        file.flush();
        assert(file);
        if(start%(block*8)==0 || start+n==int(jobs.size()))cerr<<start+n<<"/"<<jobs.size()<<endl;
    }
}
