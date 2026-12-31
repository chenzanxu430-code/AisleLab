function [level,q,live]=select35(c,pending,available,remaining,t)
%SELECT35 Nine-way inherited gate plus sixteen continuous residual prices.
q=zeros(1,16);live=[];
if any(strcmp(c.mode,{'Hard35'}))
    level=8*(c.n==128 || mean(min(c.catalogueHome,[],2))>=12);return
end
[level,live]=select33(c,pending,available,remaining,t);
if strcmp(c.mode,'NoPrice35'),return;end
live([4 7 8])=[min(numel(pending),48)/24-1 min(remaining,40)/20-1 min(t-c.release(pending(1)),220)/110-1];
if strcmp(c.mode,'Static35'),live(4:8)=0;end
if strcmp(c.mode,'Bias35'),live(:)=0;end
w=c.net35;h=zeros(1,4);
for i=1:4
    a=w(9*i);
    for j=1:8,a=a+live(j)*w(9*(i-1)+j);end
    h(i)=tanh(a);
end
span=[480 520 1150 720 740 1900 850 490 560 600 300 70 1050 1800 1500 490];
for i=1:16
    a=w(36+5*i);
    for j=1:4,a=a+w(36+5*(i-1)+j)*h(j);end
    q(i)=round(span(i)*max(-1,min(1,a)));
end
end
