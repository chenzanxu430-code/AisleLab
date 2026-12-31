function cols=assign261(cost)
%ASSIGN261 Minimum cost one-to-one assignment, rows <= columns.
% Primal-dual shortest augmenting paths. Deterministic first-column ties.
[m,n]=size(cost);assert(n>=m && all(isfinite(cost(:))));
u=zeros(m,1);v=zeros(1,n+1);owner=zeros(1,n+1);
for i=1:m
    owner(1)=i; at=1; slack=inf(1,n+1); prev=zeros(1,n+1); used=false(1,n+1);
    while owner(at)~=0
        used(at)=true; r=owner(at); j=find(~used);
        alt=cost(r,j-1)-u(r)-v(j);
        better=alt<slack(j); dest=j(better);
        slack(dest)=alt(better); prev(dest)=at;
        [d,k]=min(slack(j)); roots=owner(used);
        u(roots)=u(roots)+d;v(used)=v(used)-d;slack(j)=slack(j)-d;
        at=j(k);
    end
    while at~=1
        b=prev(at); owner(at)=owner(b);at=b;
    end
end
cols=zeros(m,1);j=find(owner(2:end)~=0);cols(owner(j+1))=j;
end
