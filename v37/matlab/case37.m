function r=case37(n,seed,layout,pulse,method)
%CASE37 Native synchronous simulation, including the feedback cache.
%   r = case37(128,974230,8,true,'Main37');
if nargin<1,n=128;end
if nargin<2,seed=974230;end
if nargin<3,layout=8;end
if nargin<4,pulse=true;end
if nargin<5,method='Main37';end
c=config37(n,seed,layout,pulse,method);
x=c.x0; m=zeros(c.nm37,1);limit=512;
X=zeros(c.nx,limit);U=zeros(c.nu,limit);K=zeros(limit,11);
M=zeros(c.nm37,limit);D=zeros(c.nd37,limit);
for i=1:4001
    X(:,i)=x;M(:,i)=m;K(i,:)=kpi261(x,c);
    z=observe261(x,c);
    [u,mm,d]=control37(z,m,c);
    U(:,i)=u;D(:,i)=d;
    if K(i,3)==c.J && K(i,5)==0,break;end
    x=plant261(z,u,c);m=mm;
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
events=cell2struct(num2cell(D(:,D(2,:)>0)),c.fields37,1);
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
