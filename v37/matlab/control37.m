function [u,next,d] = control37(x,memory,c)
%CONTROL37 One deterministic decision, with a four-branch shared step cap.
% Repeated calls at the same tick have no effect on controller memory.
n=c.n;t=x(1);base=c;base.mode='Neural35';
next=memory;d=zeros(c.nd37,1);d(1)=t;
d(8:10)=[memory(3);memory(4);memory(3)-memory(4)];
branches=memory(end-1);left=c.stepLimit37-x(end-1);
d(20)=-1;d(24:26)=[branches;left;memory(end)];
if t<112 || nnz(x(7+10*n:end-3)==0)>16 || mod(t,2)~=0
    u=proposal37(x,base); return
end
[u,detail]=proposal37(x,base);
if u(end-5)~=1,return;end
assert(all(c.release<=t) && isempty(c.bms));
index=memory(1)+1;next(1)=index;d(2)=index;
if index>3 || (index==3 && c.fixed37) || memory(end),return;end
% Reuse only a prediction made with the identical frozen policy and input.
% Ignore accounting-only counters. Facility energy is part of the state.
saved=reshape(memory(7:c.nm36),c.nx,3);hit=false;
if index>1 && ~c.fixed37
    use=[1:c.nx-3 c.nx];
    hit=isequal(x(use),saved(use,1)) && saved(1,3)>t;
    if ~hit,next(5)=memory(5)+1;d(5)=1;end
end
if index==3
    left=min(left,memory(3)-memory(4));
    % The default is already cached. Its suffix must fit the saved credit,
    % while only the new simulation consumes the shared remaining budget.
    if ~hit || saved(1,3)-t>memory(3)-memory(4)
        next(6)=memory(6)+1;d(17)=1;return
    end
end
if left<=0 || branches+2-hit>c.branchLimit37
    next(6)=memory(6)+1;d(17)=1;next(end)=1;d(26)=1;return
end
% The pair differs in order assignments. B is the default, A the challenge.
a=u;Y=zeros(n,4);M=detail.A;
Y(M(:,2),:)=[M(:,[1 3 4]) ones(size(M,1),1)];
a(3:2+4*n)=Y(:);a(end-2)=0;
a(end-4)=detail.priceTable(detail.orderIds==M(1,1),5);
% The two modeled outages have ended. Branches cannot initiate reviews.
base.disturb=false;base.suffixOnly=true;
if hit
    pb=[saved(:,2) zeros(c.nx,1) saved(:,3)];nb=0;
    next(2)=memory(2)+1;
    if index==2,next(3)=saved(1,3)-t;end
else
    [pb,nb]=advance(x,u,base,left);
    left=left-nb;
end
na=0;done=false;
if left>0,[pa,na,done]=advance(x,a,base,left);end
if index==3,next(4)=memory(4)+na;end
next(end-1)=branches+(na>0)+(nb>0);
next(end)=~done;
d(3:4)=[1;double(hit)];d(6:11)=[na;nb;next(3);next(4);next(3)-next(4);done];
d(18)=pb(1,3);
d(24:26)=[next(end-1);c.stepLimit37-x(end-1)-na-nb;next(end)];
assert(next(4)<=next(3) && d(25)>=0 && d(24)<=c.branchLimit37);
if done
    A=summary261(pa(:,3),base);B=summary261(pb(:,3),base);
    lag=pa(7+10*n:end-3,3)-pb(7+10*n:end-3,3);
    [take,dg]=gate37(A,B,lag,c.rush,index,c.adapt37);
    d([12:16 19:23])=dg;
    if take,u=a;chosen=pa;else,chosen=pb;end
    if ~c.fixed37,next(7:c.nm36)=chosen(:);end
end
u(end-6)=na+nb;u(end-5)=2;
end

function [out,steps,complete]=advance(x,cmd,base,cap)
% Include the current action in the paid steps. A timeout keeps B.
out=zeros(base.nx,3);count=0;complete=false;
for steps=1:cap
    x=plant261(x,cmd,base);
    J=x(7+10*base.n:end-3);
    if all(J>0 & J<=x(1)) && ~any(x(7:6+base.n)>0 & x(7:6+base.n)<10)
        out(:,3)=x;complete=true;return
    end
    if steps==cap,return;end
    cmd=proposal37(x,base);
    if count<2 && cmd(end-5)==1 && x(1)>=112 && nnz(J==0)<=16
        count=count+1;out(:,count)=x;
    end
end
end
