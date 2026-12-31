function [grant,next,diag]=grant38(x,wait,c)
%GRANT38 Arbitrate only among robots already in a station queue.
% A station finishing this tick is still locked until the next sample.
n=c.n;t=x(1);R=reshape(x(7:6+10*n),n,10);ph=R(:,1);
q=ph==4;b=ph==7;
grant=zeros(n,1);diag=zeros(8,1);next=zeros(n,1);
ids=find(q | b);if isempty(ids),return;end
station=[R(:,4) R(:,5)+24];
loc=station(ids+n*b(ids));
locked=false(48,1);locked([R(ph==5,4);R(ph==8,5)+24])=true;
if c.disturb && t>=72 && t<112,locked(25:30)=true;end
score=zeros(numel(ids),1);
if c.guard38
    jobs=R(ids,3);age=t-c.release(jobs);
    limit=c.T38;
    if ~c.fixed38,limit=max(1,limit-min(floor(age/16),8));end
    score=(wait(ids)>=limit).*(10000+10*wait(ids))+c.R38*c.rush(jobs)+c.Y38*age;
end
% Ascending iteration and strict comparison break ties by robot ID.
owner=zeros(48,1);first=owner;best=-inf(48,1);
for a=1:numel(ids)
    h=loc(a);
    if locked(h),continue;end
    if first(h)==0,first(h)=ids(a);end
    if score(a)>best(h),owner(h)=ids(a);best(h)=score(a);end
end
grant(owner(owner>0))=1;
next(ids)=(wait(ids)+1).*(1-grant(ids));
changed=owner~=first;
diag=[nnz(q);nnz(b);sum(grant(q));sum(grant(b));max([0;wait(q)]);...
    max([0;wait(b)]);nnz(changed(1:24));nnz(changed(25:48))];
end
