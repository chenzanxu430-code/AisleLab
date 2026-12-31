function [u,next,d] = control36(x,memory,c)
%CONTROL36 Pure action with an explicit cache. No mutable rollout state.
% Counters: eligible, hits used, saved B steps, spent credit, misses, skips.
% Three columns follow: next eligible state, following eligible state, end.
% Only the second and third reviews can consume a cached outcome.
n=c.n; t=x(1); method=c.mode; base=c; base.mode='Neural35';
next=memory; d=zeros(c.nd36,1); d(1)=t;
d(8:10)=[memory(3);memory(4);memory(3)-memory(4)];
if t<112 || nnz(x(7+10*n:end-3)==0)>16 || mod(t,2)~=0
    u=control261(x,base); return
end
[u,detail]=control261(x,base);
if u(end-5)~=1,return;end
assert(all(c.release<=t) && isempty(c.bms));
index=memory(1)+1; next(1)=index; d(2)=index;
carry=strcmp(method,'Carry36'); fixed=strcmp(method,'Fixed35');
if index>3 || (index==3 && ~carry),return;end
% Compare the complete sample except the review count and branch-step ledger.
% The plant's facility energy at x(end) stays in the comparison.
saved=reshape(memory(7:end),c.nx,3);
hit=false;
if index>1 && ~fixed
    use=[1:c.nx-3 c.nx];
    hit=isequal(x(use),saved(use,1)) && saved(1,3)>t;
    if ~hit, next(5)=memory(5)+1;d(5)=1;end
end
cap=1800;
if index==3
    cap=memory(3)-memory(4);
    % A cache miss can always use the original two-review budget, but
    % it never authorizes any additional work on the optional third pair.
    if ~hit || cap<=0 || saved(1,3)-t>cap
        next(6)=memory(6)+1;d(17)=1;return
    end
end
% The exact immediate and deferred batches come from the original bidder.
a=u; Y=zeros(n,4); M=detail.A;
Y(M(:,2),:)=[M(:,[1 3 4]) ones(size(M,1),1)];
a(3:2+4*n)=Y(:);a(end-2)=0;
a(end-4)=detail.priceTable(detail.orderIds==M(1,1),5);
% At t>=112 all modeled disruptions have ended. Continue with the same
% no-review pricing policy. Both branches include the current action.
base.disturb=false; base.suffixOnly=true;
[pa,na,done]=advance(x,a,base,cap);
if hit
    pb=[saved(:,2) zeros(c.nx,1) saved(:,3)];nb=0;
    next(2)=memory(2)+1;
    if index==2,next(3)=saved(1,3)-t;end
else
    [pb,nb,ok]=advance(x,u,base,1800);assert(ok);
end
if index==3,next(4)=memory(4)+na;else,assert(done);end
assert(next(4)<=next(3));
d(3:4)=[1;double(hit)];d(6:11)=[na;nb;next(3);next(4);next(3)-next(4);done];
d(18)=pb(1,3);
takeA=false;
if done
    A=summary261(pa(:,3),base);B=summary261(pb(:,3),base);
    lag=pa(7+10*n:end-3,3)-pb(7+10*n:end-3,3);
    rush=max([0;lag(c.rush~=0)]);ordinary=max([0;lag(c.rush==0)]);
    six=A.rate>=B.rate && A.wh<=B.wh && A.rush<=B.rush && ...
        A.ordinary<=B.ordinary && A.p99<=B.p99 && A.maximum<=B.maximum;
    protect=(index<3) || (rush<=0 && ordinary<=5);
    takeA=six && protect && A.utility>B.utility+1e-8;
    d(12:16)=[six;protect;takeA;rush;ordinary];d(19)=A.utility-B.utility;
end
if takeA,u=a;chosen=pa;else,chosen=pb;end
u(end-6)=na+nb;u(end-5)=2;
if ~fixed,next(7:end)=chosen(:);end
end

function [out,steps,complete]=advance(x,cmd,base,cap)
% Save only states visited during the charged branch. At the second
% review a kept B may need the second checkpoint from the first branch.
out=zeros(base.nx,3); count=0; complete=false;
for steps=1:cap
    x=plant261(x,cmd,base);
    J=x(7+10*base.n:end-3);
    if all(J>0 & J<=x(1)) && ~any(x(7:6+base.n)>0 & x(7:6+base.n)<10)
        out(:,3)=x; complete=true;return
    end
    if steps==cap,return;end
    cmd=control261(x,base);
    if count<2 && cmd(end-5)==1 && x(1)>=112 && nnz(J==0)<=16
        count=count+1;out(:,count)=x;
    end
end
end
