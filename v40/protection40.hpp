// All nine strategies see the same work and station availability.
// The pre-dispatch trigger is evaluated in two-second ticks.
#include "admission38.hpp"
struct Candidate40 {
    bool on=false, fixed=false, pool=true, match=true, route=true;
    bool group=false, fast=false;
    static constexpr int Same=13500,Group=2000,To=108;
    int T=50,C=4,S=5,E=-150,Brake=0,Z=250,H2=135;
    void upgrade(char code){
        if(code=='g'||code=='h'||code=='v'||code=='c')return;
        group=code!='a'; fast=code!='e';
        if(code!='b'){
            T=50; C=1; S=1;
            E=240; Brake=-200;
        }
        if(code!='d'){Z=570; H2=15;}
    }
    // Target, queue and distance sensitivity, promotion, refill and match.
    static constexpr int B=0, W=260, A=15, Q=4800;
    // When many jobs are visible, prefer reachable pickups to long detours.
    static constexpr int Far=-200, Adv=-255, Nmid=-95, O=250;
    // Reconsider vehicle return, urgent overlap, pack workload and station rank.
    static constexpr int Y=145, D=35, V=-30, X=110, Protect=150;
    static constexpr int Jq=0, Kb=2, Rush=20000;
    int excess(int age,int count,int span,int best)const{
        int target=T-(fixed?0:(C*min(80,count)+S*span+B*best)/10);
        return max(0,age-target);
    }
    int stage(int remaining,int count,int best,int span)const{
        int load=count>=64?Far*best+Adv*span:0;
        return load+(count<=48?Brake*best:0)+(remaining>96 ? E*best : (remaining>40 ? Nmid : O)*span);
    }
};
