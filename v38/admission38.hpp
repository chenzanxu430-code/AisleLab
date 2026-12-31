// Controller choices shared by the benchmark and audited examples.
// A tick is two seconds. Prices use the baseline integer scale.
struct Protection38 {
    bool guard=false, fixed=false, route=false;
    int adjust(bool rush,int remaining,int age,int count,int best,int span) const {
        int value=0;
        if (guard) {
            // Translate a service target into a dispatch deadline. A long trip
            // or a full visible queue should start earlier. Never inspect
            // unarrived job locations or realized outcomes.
            int deadline=rush ? 64 : 128;
            if(!fixed)deadline-=best+span+min(count,64)/4;
            value+=(count>=64?75:420)*age+160*max(0,age-deadline);
        }
        if (route && !rush) {
            if(remaining>96)value-=(count>=64?-65:280)*best;
            else if(remaining>40)value+=110*span;
            else value+=100*(span+best);
        }
        return value;
    }
    int priority(bool rush,int age,int waited) const {
        int trigger=fixed ? 11 : 11-min(age/16,8);
        return (waited>=trigger?10000+10*waited:0)+300*int(rush)+age;
    }
};

// Rank ready jobs only. The common plant still controls occupancy, freezes,
// service times and discharge. Unselected vehicles accumulate waiting ticks.
struct Grants38 {
    int chosen[2*K],best[2*K];
    explicit Grants38(bool active){
        if(active)fill_n(chosen,2*K,-1);
    }
    void bid(int k,int v,int score){
        if(chosen[k]<0 || score>best[k]){chosen[k]=v;best[k]=score;}
    }
};
