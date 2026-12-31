function [u,detail]=dispatch30(x,u,c,R,J,t,k,pending,free)
%DISPATCH30 Quote released tasks, select a robot set and match before service.
% Candidate keys, assignment matrices and station scores use integer prices.
% Rows in P and Z correspond to pending(:), not to the full episode.
pending=pending(:);free=free(:);
ph=R(:,1);count=numel(pending);m=min([4 numel(free) count]);p=min(16,count);
tab=arrivals30(R,ph,t,c,k);
[hard,sector]=min(c.toQC(pending,1:k),[],2);
queued=nnz(ph==4 | ph==7);active=nnz(ph>=1 & ph<=8);
crowd=min(1,(tab.q(sector)+tab.b(sector))/12+queued/32+.25*active/c.n);
closed=all(c.release<=t);
tail=closed*max(0,1-count/48);
wave=min(1,nnz(c.release<=t & c.release>t-8)/32);
rush=c.rush(pending);age=t-c.release(pending);
[P,Z]=prices30(c.net30,[rush repmat(tail,count,1) crowd repmat(wave,count,1)],c.mode);

% The minimum over column-major coordinates breaks ties by vehicle, then job.
penalty=P(:,2).*hard+P(:,3).*age;
base=1000*c.fromHome(pending,free)+P(:,1).*c.back(sector,free)-70000*rush-penalty;
agents=zeros(m,1);rows=zeros(p,1);
for i=1:m
    [~,idx]=min(base(:));[a,b]=ind2sub(size(base),idx);
    agents(i)=free(b);rows(i)=a;base(a,:)=Inf;base(:,b)=Inf;
end
if p>m
    key=1000*min(c.fromHome(pending,agents),[],2)-45000*rush-120*age;
    key(rows(1:m))=Inf;
    [~,order]=sort(key);rows(m+1:p)=order(1:p-m);
end
pool=pending(rows);
% The return component receives 15 percent weight for urgent loads.
coef=P(rows,4)'.*(100-85*rush(rows)');
now=1000*c.fromHome(pool,agents)'+floor((coef.*c.back(sector(rows),agents)'+50)/100) ...
    -penalty(rows)'-68000*rush(rows)';
a=assign261(now);b=a;
if closed && p>m
    % Distinct deferred slots are sorted by readiness then vehicle identifier.
    eta=R(:,2)+4*(ph==1)+(ph>=1 & ph<=2).*R(:,7)+8*(ph>=1 & ph<=4)+...
        (ph>=1 & ph<=5).*R(:,8)+11*(ph>=1 & ph<=7)+(ph>=1 & ph<=8).*R(:,9);
    charging=ph==10;eta(charging)=ceil((648000-R(charging,6))/2160);
    eta(agents)=Inf;[~,s]=sort(eta);s=s(1:p-m);
    later=max(1,eta(s))+c.fromHome(pool,s)';
    due=later+age(rows)'+hard(rows)'+42;
    quote=1000*later+floor((coef.*c.back(sector(rows),s)'+50)/100)+...
        360*max(0,due-155)+1000*rush(rows)'.*max(0,due-65);
    slot=floor((P(rows,5)'.*quote+500)/1000);
    choice=assign261([now;slot]);b=choice(1:m);
end

different=find(a~=b,1);useB=~isempty(different);
check=useB && strcmp(c.mode,'Fixed30') && t>=112 && c.J-nnz(J)<=16 && x(end-2)<2;
trial=[];flag=double(useB);
if ~useB || check || nargout>1
    A=station30(c,k,pool(a),agents,P(rows(a),:),tab);
    u=fill30(u,A,c.n,1);
end
if useB
    B=station30(c,k,pool(b),agents,P(rows(b),:),tab);
    alt=fill30(u,B,c.n,2);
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
    detail=struct('prices',P(first,:)/1000,'inputs',Z(first,:),...
        'priceTable',P/1000,'inputTable',Z,'orderIds',pending,'A',A,'B',B,...
        'trial',trial,'pending',count,'tick',t,'pool',pool,'agents',agents,...
        'capacity',k,'usedB',useB);
end
end

function u=fill30(u,M,n,label)
Y=zeros(n,4);Y(M(:,2),:)=[M(:,[1 3 4]) label*ones(size(M,1),1)];
u(3:2+4*n)=Y(:);
end

function tab=arrivals30(R,ph,t,c,k)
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
end

function M=station30(c,k,jobs,agents,w,tab)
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
urgent=c.rush(jobs);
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
