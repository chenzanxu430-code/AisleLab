function [u,detail]=dispatch29(x,u,c,R,J,t,k,pending,free)
%DISPATCH29 Context-conditioned bids and station prices from the first batch.
% Same candidate pool as V28. Commit stations only for the selected edges.
[agents,pool,m,p]=pool29(c,t,pending,free);
ph=R(:,1);
[w,z]=prices29(c.net29,numel(pending),nnz(ph>0 & ph<=8),nnz(ph==4 | ph==7),...
              sum(c.rush(pending)),nnz(J),k);
if strcmp(c.mode,'NoBid29'),w(1:4)=[.52 .20 .11 .82];end
rush=c.rush(pool)';age=t-c.release(pool)';
d=c.fromHome(pool,agents)';hard=min(c.toQC(pool,1:k),[],2)';
% Approximate return to each agent's home from its closest QC/packing sector.
[~,sector]=min(c.toQC(pool,1:k),[],2);
ret=c.back(sector,agents)';
now=d+w(1)*ret.*(1-.85*rush)-w(2)*hard-w(3)*age-68*rush;
a=assign261(now);
b=a;
if ~any(c.release>t) && p>m
    eta=R(:,2)+(ph==1)*4+(ph>=1 & ph<=2).*R(:,7)+(ph>=1 & ph<=4)*8+...
        (ph>=1 & ph<=5).*R(:,8)+(ph>=1 & ph<=7)*11+(ph>=1 & ph<=8).*R(:,9);
    charging=ph==10;eta(charging)=ceil((648000-R(charging,6))/2160);
    eta(agents)=Inf;[~,s]=sort(eta);s=s(1:p-m);
    later=max(1,eta(s))+c.fromHome(pool,s)';
    % Deferred slots keep distinct owners. Apply congestion and tail pressure.
    cost=later+w(1)*c.back(sector,s)'.*(1-.85*rush)+.36*max(0,later+age+hard+42-155)+ ...
        rush.*max(0,later+age+hard+42-65);
    cols=assign261([now;w(4)*cost]);b=cols(1:m);
end
diff=find(a~=b,1);doCheck=~isempty(diff) && strcmp(c.mode,'Fixed29') && ...
    t>=112 && c.J-nnz(J)<=16 && x(end-2)<2;
trial=[];select=~isempty(diff);flag=double(select);
tab=arrivals29(R,ph,t,c,k);
if ~select || doCheck
    A=station29(c,t,k,pool(a),agents,w,tab);
    u=fill29(u,A,c.n,1);
end
if select
    B=station29(c,t,k,pool(b),agents,w,tab);
    alt=fill29(u,B,c.n,2);
    if doCheck
        flag=2;trial=fork28(x,u,alt,c);
        select=~trial.takeA;
    end
    if select,u=alt;end
    if doCheck,u(end-6)=trial.steps;end
    % Slot 2 logs the learned opportunity price, not a utility difference.
    u(end-5:end)=[flag;w(4);0;double(select);pool(a(diff));pool(b(diff))];
end
if nargout>1
    if ~exist('A','var'),A=station29(c,t,k,pool(a),agents,w,tab);end
    if ~exist('B','var'),B=A;end
    detail=struct('prices',w,'inputs',z,'A',A,'B',B,'trial',trial,'pending',numel(pending),...
        'tick',t,'pool',pool,'agents',agents,'capacity',k,'usedB',select);
end
end

function u=fill29(u,M,n,label)
Y=zeros(n,4);Y(M(:,2),:)=[M(:,[1 3 4]) repmat(label,size(M,1),1)];
u(3:2+4*n)=Y(:);
end

function tab=arrivals29(R,ph,t,c,k)
% A triangular kernel counts potential service overlap, in ticks. The clocks
% are estimated from current vehicle phases, not from a simulation rollout.
i=find(ph>=1 & ph<=5);j=find(ph>=1 & ph<=8);
tab.q=8*accumarray(R(i,4),1,[24 1]);
tab.b=11*accumarray(R(j,5),1,[24 1]);
tab.pause=double(c.disturb && t>=72 && t<112)*(112-t);
tab.eta=~strcmp(c.mode,'NoETA29');
if ~tab.eta,return;end
aq=R(:,2)+(ph==1)*4+(ph<=2).*R(:,7);
aq(ph==5)=aq(ph==5)-8;
ab=aq+8+R(:,8);ab(ph>=6)=R(ph>=6,2);ab(ph==8)=ab(ph==8)-11;
n=256;
q=accumarray([aq(i)+12,R(i,4)],1,[n 24]);
b=accumarray([ab(j)+12,R(j,5)],1,[n 24]);
tab.Q=conv2(q(:,1:k),(8-abs(-7:7))','same');
tab.B=conv2(b(:,1:k),(11-abs(-10:10))','same');
end

function M=station29(c,t,k,jobs,agents,w,tab)
% Exhaust the k^2 pairs once per chosen edge. Within a batch, place urgent
% loads first and charge later edges for overlap with their predecessors.
m=numel(agents);M=[jobs(:) agents(:) zeros(m,2)];
grid=c.menu(k/8);q=grid.q;b=grid.b;leg=grid.leg;
g=c.toQC(jobs,q)';back=c.back(b,agents);
base=c.fromHome(sub2ind(size(c.fromHome),jobs,agents));
aq=g+4+base(:)';ab=aq+8+leg;
coarse=tab.q(q)+tab.b(b);
if tab.eta
    % Each column is a full grid. Table supports arrivals through tick 244.
    overlap=tab.Q(aq+12+256*(q-1))+tab.B(ab+12+256*(b-1));
else
    overlap=0;
end
delay=w(7)*coarse+w(8)*overlap+max(0,tab.pause-ab).*(b<=6);
score=(w(5)*(g+leg)+delay).*(1+w(9)*c.rush(jobs)')+w(6)*back+...
       w(10)*max(q,b);
[~,order]=sort(-c.rush(jobs));order=order(:)';
for ix=1:m
    a=order(ix);[~,h]=min(score(:,a));
    M(a,3:4)=[q(h) b(h)];
    if tab.eta && ix<m
        rest=order(ix+1:end);
        block=(q==q(h)).*max(0,8-abs(aq(:,rest)-aq(h,a)))+ ...
              (b==b(h)).*max(0,11-abs(ab(:,rest)-ab(h,a)));
        score(:,rest)=score(:,rest)+(w(7)+w(8))*block;
    end
end
end

