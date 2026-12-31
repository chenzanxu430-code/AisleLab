// All nine strategies see the same work and station availability.
// The pre-dispatch trigger is evaluated in two-second ticks.
#include "admission38.hpp"
struct Candidate39 {
    bool on=false, fixed=false, pool=true, match=true, route=true;
    // Target, queue and distance sensitivity, promotion, refill and match.
    static constexpr int T=50, C=4, S=5, B=0, W=260, A=15, Q=4800;
    // When many jobs are visible, prefer reachable pickups to long detours.
    static constexpr int E=-150, Far=-200, Adv=-255, Nmid=-95, O=250;
    // Reconsider vehicle return, urgent overlap, pack workload and station rank.
    static constexpr int Y=145, Z=250, D=35, V=-30, X=110, Protect=150;
    static constexpr int Jq=0, Kb=2, Rush=20000, H2=135;
    int excess(int age,int count,int span,int best)const{
        int target=T-(fixed?0:(C*min(80,count)+S*span+B*best)/10);
        return max(0,age-target);
    }
    int stage(int remaining,int count,int best,int span)const{
        int load=count>=64?Far*best+Adv*span:0;
        return load+(remaining>96 ? E*best : (remaining>40 ? Nmid : O)*span);
    }
};
