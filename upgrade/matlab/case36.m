function r=case36(n,seed,layout,pulse,method)
%CASE36 Native synchronous simulation, including the feedback cache.
%   r = case36(128,974230,8,true,'Carry36');
if nargin<1,n=128;end
if nargin<2,seed=974230;end
if nargin<3,layout=8;end
if nargin<4,pulse=true;end
if nargin<5,method='Carry36';end
c=config36(n,seed,layout,pulse,method);
x=c.x0; m=zeros(c.nm36,1);limit=512;
X=zeros(c.nx,limit);U=zeros(c.nu,limit);K=zeros(limit,11);
M=zeros(c.nm36,limit);D=zeros(c.nd36,limit);
for i=1:4001
    X(:,i)=x;M(:,i)=m;K(i,:)=kpi261(x,c);
    z=observe261(x,c);
    [u,mm,d]=control36(z,m,c);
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
stats.fixedBudget=stats.steps+stats.remaining;
events=cell2struct(num2cell(D(:,D(2,:)>0)),c.fields36,1);
r=struct('K',K,'X',X,'c',c,'U',U,'stats',stats,'memory',M,...
    'diagnostics',D,'events',{events});
assert(isequal(X(end-2:end-1,:),[zeros(2,1) cumsum([double(flags(1:end-1)==2);U(end-6,1:end-1)],2)]));
assert(isequal(U(end-6,:),sum(D(6:7,:),1)) && stats.remaining>=0);
assert(all(D(14,:)<=D(11,:) & D(14,:)<=D(12,:) & D(14,:)<=D(13,:)));
assert(all(D(14,:)<=double(D(19,:)>1e-8)));
assert(stats.reviews<=2+strcmp(c.mode,'Carry36') && stats.spent<=stats.saved);
end
