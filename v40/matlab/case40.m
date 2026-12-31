function r=case40(n,seed,layout,pulse,method)
%CASE40 Native synchronous simulation, including the feedback cache.
%   r = case40(128,974125,8,false,'Main40');
if nargin<1,n=128;end
if nargin<2,seed=974125;end
if nargin<3,layout=8;end
if nargin<4,pulse=false;end
if nargin<5,method='Main40';end
c=config40(n,seed,layout,pulse,method);
x=c.x0; m=zeros(c.nm38,1);limit=512;
X=zeros(c.nx,limit);U=zeros(c.nu38,limit);K=zeros(limit,11);
M=zeros(c.nm38,limit);D=zeros(c.nd38,limit);
for i=1:4001
    X(:,i)=x;M(:,i)=m;K(i,:)=kpi261(x,c);
    z=observe261(x,c);
    [u,mm,d]=control40(z,m,c);
    U(:,i)=u;D(:,i)=d;
    if K(i,3)==c.J && K(i,5)==0,break;end
    x=plant38(z,u,c);m=mm;
end
assert(i<4001,'Service horizon exhausted.');
X=X(:,1:i);U=U(:,1:i);K=K(1:i,:);M=M(:,1:i);D=D(:,1:i);
stats=summary261(x,c);flags=U(end-5,:);
stats.pairs=nnz(flags>0);stats.swaps=nnz(U(end-2,:));
stats.reviews=nnz(flags==2);stats.steps=sum(U(end-6,:));
stats.eligible=m(1);stats.overrides=nnz(flags==2 & U(end-2,:)==0);
stats.hits=m(2);stats.saved=m(3);stats.credit=m(3);stats.spent=m(4);
stats.remaining=m(3)-m(4);stats.misses=m(5);stats.skips=m(6);
stats.stepLimit=c.stepLimit37;stats.branchLimit=c.branchLimit37;
stats.branches=m(end-1);stats.stepsLeft=c.stepLimit37-stats.steps;
stats.timeouts=nnz(D(3,:) & ~D(11,:));
stats.extra=nnz(D(2,:)==3 & D(3,:));stats.admitted=nnz(D(2,:)==3 & D(14,:));
stats.vehicleJ=x(4);stats.facilityJ=x(end);
cap=D(20,D(20,:)>=0);if isempty(cap),cap=-1;end
stats.limitTicks=cap;
stats.maxWaitQC=max(D(31,:));stats.maxWaitPack=max(D(32,:));
stats.changedQC=sum(D(33,:));stats.changedPack=sum(D(34,:));
stats.waitQC=sum(D(27,:)-D(29,:));stats.waitPack=sum(D(28,:)-D(30,:));
assert(sum(D(29,:))==c.J && sum(D(30,:))==c.J);
assert(isequal(sum(U(3+4*n:2+5*n,:),1),D(29,:)+D(30,:)));
assert(all(sum(M(7:6+n,:),1)>=0) && ~any(M(7:6+n,end)));
if c.new38,assert(stats.reviews==0 && stats.steps==0 && stats.branches==0);end
events=cell2struct(num2cell(D(:,D(2,:)>0)),c.fields38,1);
r=struct('K',K,'X',X,'c',c,'U',U,'stats',stats,'memory',M,...
    'diagnostics',D,'events',{events});
assert(isequal(X(end-2:end-1,:),[zeros(2,1) cumsum([double(flags(1:end-1)==2);U(end-6,1:end-1)],2)]));
assert(isequal(U(end-6,:),sum(D(6:7,:),1)) && stats.remaining>=0);
assert(all(D(14,:)<=D(11,:) & D(14,:)<=D(12,:) & D(14,:)<=D(13,:)));
assert(all(D(14,:)<=double(D(19,:)>1e-8)));
assert(stats.reviews<=2+~c.fixed37 && stats.spent<=stats.saved);
assert(stats.steps<=c.stepLimit37 && stats.branches<=c.branchLimit37);
assert(isequal(D(24,:),cumsum(sum(D(6:7,:)>0,1))));
assert(isequal(D(25,:),c.stepLimit37-cumsum(U(end-6,:))));
assert(isequal(D(3,:),double(flags==2)));
assert(isequal(D(14,:),double(flags==2 & U(end-2,:)==0)));
assert(isequal(M(end-1,2:end),D(24,1:end-1)));
assert(all(K(end,[2 3 5])==[0 c.J 0]));
end
