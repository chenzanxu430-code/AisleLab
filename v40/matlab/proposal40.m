function [u,detail]=proposal40(x,c)
%PROPOSAL40 Price the current assignment and its deferred slots directly.
% No rollout is required. Ties use the same robot and order ordering.
detail=[];c.mode='Neural35';
n=c.n;t=x(1);R=reshape(x(7:6+10*n),n,10);J=x(7+10*n:end-3);
pending=find(c.release<=t & J==0);free=find(R(:,1)==0);
k=x(2);next=x(3);
pressure=numel(pending)+sum(R(:,1)>0 & R(:,1)<=8);
if mod(t,4)==0 && t>=next
    if k==8 && pressure>=26,k=16;
    elseif k==16 && pressure>=64,k=24;
    elseif k==16 && pressure<15,k=8;
    elseif k==24 && pressure<42,k=16;
    end
    if k~=x(2),next=t+12+8*(k==8);end
end
u=[k;next;zeros(4*n+7,1)];
if mod(t,2)~=0||isempty(free)||isempty(pending),return;end
pending=pending(:);free=free(:);
ph=R(:,1);count=numel(pending);m=min([4 numel(free) count]);p=min(16,count);
remaining=c.J-nnz(J);cut=c.cut34;
[level,q34]=select35(c,pending,numel(free),remaining,t);
head=c.head33(level+1);c.fusion=head.fusion;c.table31=head.table;
c.coef31=head.coef;c.urgentCoef=head.urgent;v=c.x33;
tab=arrivals40(R,ph,t,c,k,any(c.rush(pending)));tab.last=remaining<=48;tab.remaining=remaining;
[hard,sector]=min(c.toQC(pending,1:k),[],2);
queued=nnz(ph==4 | ph==7);active=nnz(ph>=1 & ph<=8);
crowd=min(1,(tab.q(sector)+tab.b(sector))/12+queued/32+.25*active/c.n);
closed=all(c.release<=t);
tail=closed*max(0,1-count/48);
wave=min(1,nnz(c.release<=t & c.release>t-8)/32);
rush=c.rush(pending);age=t-c.release(pending);
% Attenuate pressure after a large simultaneous cohort. Only use arrivals
% in the previous 83 ticks and this tick. No hidden controller state.
window=c.release(c.release>t-84 & c.release<=t);
peak=0;if ~isempty(window),peak=max(diff(find([true;diff(window)>0;true])));end
gate=1-min(1,max(0,(peak-32)/64))*(.5+.4375*(c.n==128));
g=round(crowd*gate*8);tail=round(tail*8);wave=round(wave*8);
P=c.table31(1+rush+2*tail+18*g+162*wave,:);
P(:,1)=max(0,P(:,1)+q34(8));P(:,4)=max(0,P(:,4)+v(8)+q34(9));
P(:,5)=max(0,P(:,5)+v(18)+q34(10));
P(:,7)=max(0,P(:,7)+q34(11));P(:,10)=max(0,P(:,10)+q34(12));
P(:,6)=P(:,6)+q34(4)+cut(3)*(c.J-nnz(J)<=32)*(1-rush);
P(:,8)=P(:,8)+q34(5);
P(:,6)=P(:,6)+q34(16)*(1-rush);P(:,8)=P(:,8)+q34(15)*rush;
tab.over35=q34(14);back=c.ret33{k/8}(pending,:);
dist=c.fromHome(pending,free);coef=c.coef31;
best=min(dist,[],2);ret=coef(1)*min(dist,[],1);
add=best.*(coef(2)+coef(3)*(count<=48));
urgent=rush>0;excess=zeros(count,1);
r=c.fusion;urgentCoef=c.urgentCoef;
% Prospective home return uses the current robot state only. When a
% nearby busy robot can reach a job faster, reduce its bid for now.
eta=readyTime(R,ph);soon=find(ph>0 & eta<72);
if ~isempty(soon)
    excess=max(0,best-min(c.fromHome(pending,soon)+eta(soon)',[],2));
end
shift=-r(3)*excess+r(4)*best+r(5)*hard+r(6)*age+r(7)*max(0,age+hard+best-155);
if closed && count<=48
    shift=shift+r(18)*best+r(19)*hard-r(20)*excess;
end
shift=shift+r(17)*c.radius32(pending);
shift(urgent)=r(23)*c.radius32(pending(urgent))+r(11)*20+r(12)*best(urgent)+r(13)*hard(urgent)-...
    (r(3)+r(14))*excess(urgent)+r(15)*min(age(urgent),60);
delta=v(1)*best+v(2)*c.radius32(pending)+v(3)*hard+v(4)*age-v(7)*excess;
if closed && count<=48,delta=delta+v(5)*best+v(6)*hard;end
delta(urgent)=v(12)*20-v(13)*excess(urgent)+v(14)*best(urgent);
extra=q34(1)*best+q34(2)*c.radius32(pending)-q34(3)*excess;
if closed && count<=40,extra=extra+cut(4)*age;end
extra=extra+(q34(13)+c.guard35(4)*(remaining<=48))*(best+c.complete33{k/8}(pending));
extra(urgent)=q34(7)*best(urgent)-q34(6)*excess(urgent);
shift=shift+delta+extra;
% Keep V37's staged prices and apply the V38 route increment.
span=c.complete33{k/8}(pending);
if remaining>96
    shift=shift+(c.p37(5)*span+c.p37(6)*best).*(1-rush);
elseif remaining>40
    shift=shift+c.p37(1)*span.*(1-rush);
end
if c.route38
    if remaining>96
        if count>=64,bump=65*best;else,bump=-280*best;end
    elseif remaining>40,bump=110*span;
    else,bump=100*(span+best);
    end
    shift=shift+bump.*(1-rush);
end
deadline=-ones(size(age));
if c.guard38
    % A longer estimated trip or visible backlog calls for earlier dispatch.
    deadline=128-64*rush;
    if ~c.fixed38,deadline=deadline-best-span-floor(min(count,64)/4);end
    if count>=64,weight=75;else,weight=420;end
    shift=shift+weight*age+160*max(0,age-deadline);
end
% Make time-sensitive jobs visible before assignment. The anchored and
% extra slots remain part of the same pool of at most 16 jobs.
f=c.rule39;g40=c.rule40;
deadline=f.T-fix((f.C*min(80,count)+f.S*span+f.B*best)/10);
late=max(0,age-deadline).*(1-rush);
credit=f.W*late;
loadPrice=zeros(count,1);
if count>=64,loadPrice=f.Far*best+f.Adv*span;end
if remaining>96,bump=f.E*best;
elseif remaining>40,bump=f.N*span;
else,bump=f.O*span;
end
shift=shift+(bump+loadPrice).*(1-rush)+fix(credit*f.A/100);
poolBonus=f.Q*late*(count>p);
% For shared pickups, rank ordinary visible orders by their original line.
% Quantities, absent orders and previously assigned robots are excluded.
loc=c.pick(pending);
visible=accumarray(loc,1-rush);
same=visible(loc).*(1-rush);
groupBid=zeros(count,1);slackBid=groupBid;first=groupBid;
ordinary=find(~urgent);
if ~isempty(ordinary)
    [~,ix]=unique(loc(ordinary),'first');
    first(ordinary(ix))=1;
end
if g40.group && remaining<=g40.To
    weight=max(0,min(g40.Cap,same-1));
    groupBid=g40.Group*weight+g40.Same*first.*(same>1);
end
% Separate the quote change from the credit on current assignment rows.
% The V39 stage coefficient and 15 percent credit are already in shift.
if g40.slack
    deadline=g40.T-fix((g40.C*min(80,count)+g40.S*span)/10);
    late=max(0,age-deadline).*(1-rush);
    newCredit=f.W*late;
    slackBid=fix(newCredit*f.A/100)-fix(credit*f.A/100);
    if remaining>96,slackBid=slackBid+(g40.E-f.E)*best.*(1-rush);end
    if count<=48,slackBid=slackBid+g40.Brake*best.*(1-rush);end
    credit=newCredit;
    poolBonus=f.Q*late*(count>p);
end
shift=shift+groupBid+slackBid;
add(urgent)=urgentCoef(4)*(best(urgent)+hard(urgent));add=add+shift;

% The minimum over column-major coordinates breaks ties by vehicle, then job.
penalty=add+P(:,2).*hard+P(:,3).*age;
base=1000*dist-ret+P(:,1).*back(:,free)-70000*rush-penalty;
agents=zeros(m,1);rows=zeros(p,1);
for i=1:m
    [~,idx]=min(base(:));[a,b]=ind2sub(size(base),idx);
    agents(i)=free(b);rows(i)=a;base(a,:)=Inf;base(:,b)=Inf;
end
if p>m
    key=1000*min(c.fromHome(pending,agents),[],2)-45000*rush-120*age-shift-poolBonus;
    key(rows(1:m))=Inf;
    [~,order]=sort(key);rows(m+1:p)=order(1:p-m);
end
pool=pending(rows);
% The return component receives 15 percent weight for urgent loads.
coef=P(rows,4)'.*(100-85*rush(rows)');
now=1000*c.fromHome(pool,agents)'+floor((coef.*back(rows,agents)'+50)/100) ...
    -penalty(rows)'-68000*rush(rows)'-credit(rows)';
a=assign31(now);b=a;cost=now;choice=a;
if closed && p>m
    % Distinct deferred slots are sorted by readiness then vehicle identifier.
    eta(agents)=Inf;[~,s]=sort(eta);s=s(1:p-m);
    later=max(1,eta(s))+c.fromHome(pool,s)';
    due=later+age(rows)'+hard(rows)'+42;
    quote=1000*later+floor((coef.*back(rows,s)'+50)/100)+...
        360*max(0,due-155)+1000*rush(rows)'.*max(0,due-65);
    slot=fix((P(rows,5)'.*quote+500)/1000);
    cost=[now;slot];
    if count<=c.tail33(1)
        fleet=[agents(:);s(:)];
        travel=c.fromHome(pool,fleet)';
        finish=travel+[zeros(m,1);max(1,eta(s(:)))]+c.complete33{k/8}(pool)';
        cost=cost+c.tail33(2)*max(0,finish-c.tail33(3)).^2+c.tail33(4)*(travel+back(rows,fleet)');
        if c.guard35(1)~=0
            normal=find(~urgent);oldest=0;
            if ~isempty(normal),oldest=age(normal(min(2,numel(normal))));end
            % A deferred row cannot be issued before a later dispatch tick.
            delta=[zeros(m,1);max(0,2*ceil((1:p-m)'/4)-max(1,eta(s(:))))];
            over=min(96,max(0,finish+delta+age(rows)'-oldest-c.guard35(2)));
            cost=cost+(c.guard35(1)*over.^2+c.guard35(3)*((1:p)'>m).*finish).*(1-rush(rows)');
        end
        if cut(1)~=0
            normal=find(~urgent);ref=0;
            if ~isempty(normal),ref=age(normal(min(9,numel(normal))));end
            late=max(0,min(20,finish+age(rows)'-ref-cut(2)+10));
            cost=cost+cut(1)*late.*(1-rush(rows)');
        end
    end
    choice=assign31(cost);b=choice(1:m);
end

different=find(a~=b,1);
B=station40(c,k,pool(b),agents,P(rows(b),:),tab);
if isempty(different)
    u=fill40(u,B,n,1);
else
    u=fill40(u,B,n,2);
    u(end-5:end)=[1;P(rows(b(1)),5)/1000;0;1;pool(a(different));pool(b(different))];
end
if nargout>1
    detail=struct('pool',pool,'agents',agents,'orderIds',pending,...
        'A',pool(a),'adjustment',shift/1000,'capacity',k,'deadline',deadline,...
        'poolBonus',poolBonus,'cost',cost,'choice',choice,'credit',credit,...
        'signals',[same remaining*ones(count,1) first groupBid slackBid max(0,18-best)]);
end
end

function eta=readyTime(R,ph)
    eta=R(:,2)+4*(ph==1)+(ph>=1 & ph<=2).*R(:,7)+8*(ph>=1 & ph<=4)+...
        (ph>=1 & ph<=5).*R(:,8)+11*(ph>=1 & ph<=7)+(ph>=1 & ph<=8).*R(:,9);
    charging=ph==10;eta(charging)=ceil((648000-R(charging,6))/2160);
end

function u=fill40(u,M,n,label)
Y=zeros(n,4);Y(M(:,2),:)=[M(:,[1 3 4]) label*ones(size(M,1),1)];
u(3:2+4*n)=Y(:);
end

function tab=arrivals40(R,ph,t,c,k,hasRush)
i=find(ph>=1 & ph<=5);j=find(ph>=1 & ph<=8);
tab.live=ph==0;tab.clock=t;
tab.q=accumarray(R(i,4),1,[24 1]);tab.b=accumarray(R(j,5),1,[24 1]);
tab.pause=double(c.disturb && t>=72 && t<112)*(112-t);
aq=R(:,2)+4*(ph==1)+(ph<=2).*R(:,7)-8*(ph==5);
ab=aq+8+R(:,8);ab(ph>=6)=R(ph>=6,2);ab(ph==8)=ab(ph==8)-11;
nv=j(ph(j)<=7);
tab.bMax=accumarray(R(nv,5),ab(nv)+400,[24 1],@max)-400;
u=i(ph(i)<=4 & c.rush(R(i,3))>0);v=j(ph(j)<=7 & c.rush(R(j,3))>0);
tab.rq=accumarray(R(u,4),aq(u)+400,[24 1],@max)-400;
tab.rb=accumarray(R(v,5),ab(v)+400,[24 1],@max)-400;
% Row 12 represents relative time zero. Keep the negative starts of active
% services so their remaining intervals still contribute to future charges.
n=267;
q=accumarray([aq(i)+12,R(i,4)],1,[n 24]);
b=accumarray([ab(j)+12,R(j,5)],1,[n 24]);
tab.Q=conv2(q(:,1:k),(8-abs(-7:7))','same');
tab.B=conv2(b(:,1:k),(11-abs(-10:10))','same');
if hasRush && isfield(c,'fusion') && c.fusion(10)~=0
    % Strictly later starts. Same-time ties remain fully charged.
    tab.behindQ=conv2(q(:,1:k),[1:7 zeros(1,8)]','same');
    tab.behindB=conv2(b(:,1:k),[1:10 zeros(1,11)]','same');
end
end

function M=station40(c,k,jobs,agents,w,tab)
% Early rows of the grid are lower QC IDs for a given packing station.
% Reopen one vehicle slot at a time while leaving other assignments locked.
m=numel(agents);urgent=c.rush(jobs);order=[find(urgent);find(~urgent)];
p=c.p37;scaleOrdinary=100;protect=0;
if isfield(c,'new39') && c.new39 && c.rule39.route
    f=c.rule39;scaleOrdinary=f.Y;c.window38=f.Z;p(12)=f.X;protect=f.Protect;
    w(:,8)=w(:,8)+f.U*urgent+(f.V+f.G2*tab.last)*(1-urgent);
    w(:,6)=w(:,6)+f.D*(1-urgent)+f.H2*urgent;
    w(:,7)=w(:,7)+f.F*urgent+f.G*(1-urgent);
end
open=tab.live;open(agents)=false;
for i=order'
    if ~urgent(i) && ~c.route38,continue;end
    open(agents(i))=true;
    if urgent(i),scale=1;else,scale=scaleOrdinary;end
    cost=1000*c.fromHome(jobs(i),:)+scale*c.proxy37{k/8}(jobs(i),:);
    cost(~open)=Inf;[~,v]=min(cost);open(v)=false;agents(i)=v;
end
M=[jobs(:) agents(:) zeros(m,2)];
grid=c.menu(k/8);q=grid.q;b=grid.b;
g=c.toQC(jobs,q)';leg=g+grid.leg;
start=4+c.fromHome(sub2ind(size(c.fromHome),jobs,agents));
aq=g+start(:)';ab=leg+start(:)'+8;
assert(all(ab(:)<256),'Station ETA exceeds the common service horizon.');
n=size(tab.Q,1);r=c.fusion;v=c.x33;
overlap=tab.Q(aq+12+n*(q-1))+tab.B(ab+12+n*(b-1));
% Phase-dependent ordinary adjustments and the original neural offsets.
w(:,7)=max(0,w(:,7)+p(10)*(~tab.last)*(1-urgent));
w(:,6)=w(:,6)+r(9)+r(16)*urgent+v(9)+v(15)*urgent+...
    (v(10)+r(21))*tab.last*(1-urgent);
over=w(:,8)+c.coef31(5)+r(8)+v(11)+(c.urgentCoef(5)-c.coef31(5)+r(24)+v(16))*urgent+...
    (r(22)*tab.last+p(8+tab.last))*(1-urgent);
delay=(8*tab.q(q)+11*tab.b(b)).*w(:,7)'+overlap.*over'+...
    1000*max(0,tab.pause-ab).*(b<=6)+tab.over35*max(0,overlap-5);
if any(urgent) && r(10)~=0
    behind=tab.behindQ(aq(:,urgent>0)+12+n*(q-1))+tab.behindB(ab(:,urgent>0)+12+n*(b-1));
    delay(:,urgent>0)=delay(:,urgent>0)-r(10)*behind;
end
if protect~=0,delay=delay+protect*max(0,11*tab.b(b)-ab).*(1-urgent');end
if tab.last,delay=delay+c.coef31(6)*leg.*(1-urgent');end
% A busy packing queue near the end can hold up the last delivery.
if tab.remaining<=88
    delay=delay+p(4)*max(0,18-abs(ab-tab.bMax(b))).*max(0,tab.b(b)-3).*(1-urgent');
end
delay=delay+p(12)*max(0,ab+c.back(b,agents)+tab.clock-206).*(1-urgent');
score=(20+11*urgent').*(1000*leg+delay)+...
      20*(c.back(b,agents).*w(:,6)'+max(q,b).*w(:,10)');
for i=1:m
    a=order(i);
    if ~urgent(a)
        % Urgent jobs in this same batch already reserved their windows.
        risk=max(0,9-abs(aq(:,a)-tab.rq(q)))+max(0,14-abs(ab(:,a)-tab.rb(b)));
        score(:,a)=score(:,a)+20*c.window38*risk;
    end
    [~,h]=min(score(:,a));M(a,3:4)=[q(h) b(h)];
    if urgent(a),tab.rq(q(h))=aq(h,a);tab.rb(b(h))=ab(h,a);end
    if i<m
        rest=order(i+1:end);
        overlap=(q==q(h)).*max(0,8-abs(aq(:,rest)-aq(h,a)))+...
                (b==b(h)).*max(0,11-abs(ab(:,rest)-ab(h,a)));
        score(:,rest)=score(:,rest)+20*overlap.*w(rest,9)';
    end
end
end
