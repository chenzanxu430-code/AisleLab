function [u,detail]=dispatch31(x,u,c,R,J,t,k,pending,free)
%DISPATCH31 Quote released tasks, select a robot set and match before service.
% Candidate keys, assignment matrices and station scores use integer prices.
% Rows in P and Z correspond to pending(:), not to the full episode.
pending=pending(:);free=free(:);
ph=R(:,1);count=numel(pending);m=min([4 numel(free) count]);p=min(16,count);
neural=isfield(c,'net33');level=-1;features=[];
q34=zeros(1,12);cut=zeros(1,4);
if neural
    if isfield(c,'net35')
        [level,q34,features]=select35(c,pending,numel(free),c.J-nnz(J),t);
        cut=c.cut34;
    elseif isfield(c,'net34') || strcmp(c.mode,'Hard33')
        [level,q34,features]=select34(c,pending,numel(free),c.J-nnz(J),t);
        if isfield(c,'cut34'),cut=c.cut34;end
    else
        [level,features]=select33(c,pending,numel(free),c.J-nnz(J),t);
    end
    head=c.head33(level+1);c.fusion=head.fusion;c.table31=head.table;
    c.coef31=head.coef;c.urgentCoef=head.urgent;
    v=c.x33;
end
tab=arrivals31(R,ph,t,c,k,any(c.rush(pending)));tab.last=c.J-nnz(J)<=48;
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
switch c.mode
    case 'Raw31',gate=1;
    case 'Blind31',gate=0;
    case 'NoWave31',wave=0;
    case 'NoTail31',tail=0;
end
g=round(crowd*gate*8);tail=round(tail*8);wave=round(wave*8);
P=c.table31(1+rush+2*tail+18*g+162*wave,:);
if neural
    P(:,1)=max(0,P(:,1)+q34(8));P(:,4)=max(0,P(:,4)+v(8)+q34(9));
    P(:,5)=max(0,P(:,5)+v(18)+q34(10));
    P(:,7)=max(0,P(:,7)+q34(11));P(:,10)=max(0,P(:,10)+q34(12));
    P(:,6)=P(:,6)+q34(4)+cut(3)*(c.J-nnz(J)<=32)*(1-rush);
    P(:,8)=P(:,8)+q34(5);
    if isfield(c,'net35')
        P(:,6)=P(:,6)+q34(16)*(1-rush);P(:,8)=P(:,8)+q34(15)*rush;
        tab.over35=q34(14);
    end
    back=c.ret33{k/8}(pending,:);
else
    back=c.back(sector,:);
end
dist=c.fromHome(pending,free);coef=c.coef31;
dual=isfield(c,'fusion');
best=min(dist,[],2);ret=coef(1)*min(dist,[],1);
add=best.*(coef(2)+coef(3)*(count<=48));
urgent=rush>0;urgentCoef=coef;shift=zeros(count,1);excess=shift;
if dual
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
end
if neural
    delta=v(1)*best+v(2)*c.radius32(pending)+v(3)*hard+v(4)*age-v(7)*excess;
    if closed && count<=48,delta=delta+v(5)*best+v(6)*hard;end
    delta(urgent)=v(12)*20-v(13)*excess(urgent)+v(14)*best(urgent);
    extra=q34(1)*best+q34(2)*c.radius32(pending)-q34(3)*excess;
    if closed && count<=40,extra=extra+cut(4)*age;end
    if isfield(c,'net35')
        extra=extra+(q34(13)+c.guard35(4)*(c.J-nnz(J)<=48))*(best+c.complete33{k/8}(pending));
    end
    extra(urgent)=q34(7)*best(urgent)-q34(6)*excess(urgent);
    shift=shift+delta+extra;
end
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
    key=1000*min(c.fromHome(pending,agents),[],2)-45000*rush-120*age-shift;
    key(rows(1:m))=Inf;
    [~,order]=sort(key);rows(m+1:p)=order(1:p-m);
end
pool=pending(rows);
% The return component receives 15 percent weight for urgent loads.
coef=P(rows,4)'.*(100-85*rush(rows)');
now=1000*c.fromHome(pool,agents)'+floor((coef.*back(rows,agents)'+50)/100) ...
    -penalty(rows)'-68000*rush(rows)';
a=assign31(now);b=a;
if closed && p>m
    % Distinct deferred slots are sorted by readiness then vehicle identifier.
    if ~dual,eta=readyTime(R,ph);end
    eta(agents)=Inf;[~,s]=sort(eta);s=s(1:p-m);
    later=max(1,eta(s))+c.fromHome(pool,s)';
    due=later+age(rows)'+hard(rows)'+42;
    quote=1000*later+floor((coef.*back(rows,s)'+50)/100)+...
        360*max(0,due-155)+1000*rush(rows)'.*max(0,due-65);
    slot=floor((P(rows,5)'.*quote+500)/1000);
    cost=[now;slot];
    if neural && count<=c.tail33(1)
        fleet=[agents(:);s(:)];
        travel=c.fromHome(pool,fleet)';
        finish=travel+[zeros(m,1);max(1,eta(s(:)))]+c.complete33{k/8}(pool)';
        cost=cost+c.tail33(2)*max(0,finish-c.tail33(3)).^2+c.tail33(4)*(travel+back(rows,fleet)');
        if isfield(c,'net35') && c.guard35(1)~=0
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

different=find(a~=b,1);useB=~isempty(different);
check=useB && any(strcmp(c.mode,{'Fixed31','Fixed32','Fixed33' ,'Fixed34','Fixed35'})) && t>=112 && c.J-nnz(J)<=16 && x(end-2)<2;
trial=[];flag=double(useB);
if ~useB || check || nargout>1
    A=station31(c,k,pool(a),agents,P(rows(a),:),tab);
    u=fill31(u,A,c.n,1);
end
if useB
    B=station31(c,k,pool(b),agents,P(rows(b),:),tab);
    alt=fill31(u,B,c.n,2);
    if check
        flag=2;trial=fork28(x,u,alt,c);useB=~trial.takeA;
    end
    if useB,u=alt;end
    if check,u(end-6)=trial.steps;end
    % Diagnostic column records the slot price on the selected first edge.
    if useB,first=rows(b(1));else,first=rows(a(1));end
    u(end-5:end)=[flag;P(first,5)/1000;0;double(useB);pool(a(different));pool(b(different))];
else
    first=rows(a(1));B=A;
end
if nargout>1
    Z=[rush repmat(tail/8,count,1) g/8 repmat(wave/8,count,1)];
    detail=struct('residual34',q34,'level33',level,'features33',features,'peak',peak,'gate',gate,'rawPressure',crowd,'prices',P(first,:)/1000,'inputs',Z(first,:),...
        'priceTable',P/1000,'inputTable',Z,'orderIds',pending,'A',A,'B',B,...
        'trial',trial,'pending',count,'tick',t,'pool',pool,'agents',agents,...
        'capacity',k,'usedB',useB,'excess',excess,'adjustment',shift/1000);
end
end

function eta=readyTime(R,ph)
    eta=R(:,2)+4*(ph==1)+(ph>=1 & ph<=2).*R(:,7)+8*(ph>=1 & ph<=4)+...
        (ph>=1 & ph<=5).*R(:,8)+11*(ph>=1 & ph<=7)+(ph>=1 & ph<=8).*R(:,9);
    charging=ph==10;eta(charging)=ceil((648000-R(charging,6))/2160);
end

function u=fill31(u,M,n,label)
Y=zeros(n,4);Y(M(:,2),:)=[M(:,[1 3 4]) label*ones(size(M,1),1)];
u(3:2+4*n)=Y(:);
end

function tab=arrivals31(R,ph,t,c,k,hasRush)
i=find(ph>=1 & ph<=5);j=find(ph>=1 & ph<=8);
tab.q=accumarray(R(i,4),1,[24 1]);tab.b=accumarray(R(j,5),1,[24 1]);
tab.pause=double(c.disturb && t>=72 && t<112)*(112-t);
aq=R(:,2)+4*(ph==1)+(ph<=2).*R(:,7)-8*(ph==5);
ab=aq+8+R(:,8);ab(ph>=6)=R(ph>=6,2);ab(ph==8)=ab(ph==8)-11;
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

function M=station31(c,k,jobs,agents,w,tab)
% Early rows in the grid correspond to lower QC index at fixed packing bay.
m=numel(agents);M=[jobs(:) agents(:) zeros(m,2)];
grid=c.menu(k/8);q=grid.q;b=grid.b;
g=c.toQC(jobs,q)';leg=g+grid.leg;
start=4+c.fromHome(sub2ind(size(c.fromHome),jobs,agents));
aq=g+start(:)';ab=leg+start(:)'+8;
assert(all(ab(:)<256),'Station ETA exceeds the common service horizon.');
n=size(tab.Q,1);
overlap=tab.Q(aq+12+n*(q-1))+tab.B(ab+12+n*(b-1));
delay=(8*tab.q(q)+11*tab.b(b)).*w(:,7)'+overlap.*w(:,8)'+...
    1000*max(0,tab.pause-ab).*(b<=6);
if isfield(tab,'over35'),delay=delay+tab.over35*max(0,overlap-5);end
urgent=c.rush(jobs);
if isfield(c,'fusion')
    r=c.fusion;
    delay=delay+overlap.*(c.coef31(5)+r(8)+(c.urgentCoef(5)-c.coef31(5))*urgent');
    w(:,6)=w(:,6)+r(9)+r(16)*urgent;
    if isfield(c,'net33')
        v=c.x33;
        w(:,6)=w(:,6)+v(9)+v(15)*urgent+v(10)*tab.last*(1-urgent);
        delay=delay+overlap.*(v(11)+v(16)*urgent');
    end
    delay=delay+r(24)*overlap.*urgent';
    if tab.last
        w(:,6)=w(:,6)+r(21)*(1-urgent);
        delay=delay+r(22)*overlap.*(1-urgent');
    end
    if any(urgent) && r(10)~=0
        behind=tab.behindQ(aq(:,urgent>0)+12+n*(q-1))+tab.behindB(ab(:,urgent>0)+12+n*(b-1));
        delay(:,urgent>0)=delay(:,urgent>0)-r(10)*behind;
    end
else
    delay=delay+c.coef31(5)*overlap;
end
if tab.last,delay=delay+c.coef31(6)*leg.*(1-urgent');end
score=(20+11*urgent').*(1000*leg+delay)+...
      20*(c.back(b,agents).*w(:,6)'+max(q,b).*w(:,10)');
order=[find(urgent);find(~urgent)];
for i=1:m
    a=order(i);[~,h]=min(score(:,a));
    M(a,3:4)=[q(h) b(h)];
    if i<m
        rest=order(i+1:end);
        overlap=(q==q(h)).*max(0,8-abs(aq(:,rest)-aq(h,a)))+...
                (b==b(h)).*max(0,11-abs(ab(:,rest)-ab(h,a)));
        score(:,rest)=score(:,rest)+20*overlap.*w(rest,9)';
    end
end
end


