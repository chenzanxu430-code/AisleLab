function cols=assign31(cost)
%ASSIGN31 Exact integer matching with lazy column potentials.
% Within a shortest path, store absolute labels and settle only the next
% column. Update the dual once at augmentation. A tie prefers a free column.
[m,n]=size(cost);
if m==1,[~,cols]=min(cost);return;end
if m==n,cost=cost-min(cost,[],1);end
price=zeros(1,n);owner=zeros(1,n);
for i=1:m
    slack=cost(i,:)-price;
    % A free minimum can terminate immediately without changing prices.
    priority=owner>0;
    [~,at]=min(2*slack+priority);
    if ~owner(at),owner(at)=i;continue;end
    prev=zeros(1,n);done=false(1,n);
    while owner(at)
        done(at)=true;
        row=cost(owner(at),:)-price;
        alt=row+(slack(at)-row(at));
        improve=(alt<slack) & ~done;
        slack(improve)=alt(improve);prev(improve)=at;
        keys=2*slack+priority;keys(done)=Inf;[~,at]=min(keys);
    end
    price(done)=price(done)+(slack(done)-slack(at));
    while prev(at)
        owner(at)=owner(prev(at));at=prev(at);
    end
    owner(at)=i;
end
cols=zeros(m,1);j=find(owner);cols(owner(j))=j;
end
