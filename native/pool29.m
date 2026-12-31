function [agents,pool,m,p]=pool29(c,t,pending,free)
% Shared by all policies. Preserve the original ordering and tie breaks.
m=min([4 numel(pending) numel(free)]);
% Pick distinct robots via a deterministic greedy anchor. The order set
% may still change in either global assignment.
base=c.fromHome(pending,free)-40*c.rush(pending)-.12*(t-c.release(pending));
agents=zeros(m,1); anchor=zeros(m,1);
for h=1:m
    [~,ix]=min(base(:));[i,j]=ind2sub(size(base),ix);
    agents(h)=free(j);anchor(h)=pending(i);base(i,:)=Inf;base(:,j)=Inf;
end
key=min(c.fromHome(pending,agents),[],2)-45*c.rush(pending)-.12*(t-c.release(pending));
[~,ord]=sort(key); pool=unique([anchor;pending(ord)],'stable');
pool=pool(1:min(16,numel(pool)));p=numel(pool);
end

