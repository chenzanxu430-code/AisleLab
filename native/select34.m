function [level,q,live]=select34(c,pending,available,remaining,t)
%SELECT34 Nine-way inherited gate plus twelve continuous residual prices.
q=zeros(1,12);live=[];
if any(strcmp(c.mode,{'Hard33','Hard34'}))
    level=8*(c.n==128 || mean(min(c.catalogueHome,[],2))>=12);return
end
base=c;
if strcmp(c.mode,'NoLive34'),base.mode='NoLive33';end
if strcmp(c.mode,'NoGeo34'),base.mode='NoGeo33';end
[level,live]=select33(base,pending,available,remaining,t);
if strcmp(c.mode,'NoPrice34'),return;end
if ~strcmp(c.mode,'NoLive34')
    live([4 7 8])=[min(numel(pending),48)/24-1 min(remaining,40)/20-1 min(t-c.release(pending(1)),220)/110-1];
end
w=c.net34;h=zeros(1,4);
for i=1:4
    a=w(9*i);
    for j=1:8,a=a+live(j)*w(9*(i-1)+j);end
    h(i)=tanh(a);
end
span=[480 520 1150 720 740 1900 850 490 560 600 300 70];
for i=1:12
    a=w(36+5*i);
    for j=1:4,a=a+w(36+5*(i-1)+j)*h(j);end
    q(i)=round(span(i)*max(-1,min(1,a)));
end
end
