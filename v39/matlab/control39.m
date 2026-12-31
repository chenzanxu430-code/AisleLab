function [u,next,d]=control39(x,memory,c)
%CONTROL39 The physical state and queue ages are explicit feedback signals.
if ~c.new39
    [u,next,d]=control38(x,memory,c);return
end
n=c.n;raw=proposal39(x,c);
[grant,clocks,service]=grant39(x,memory(7:6+n),c);
next=memory;next(7:6+n)=clocks;
u=[raw(1:2+4*n);grant;raw(end-6:end)];
d=zeros(c.nd38,1);d(1)=x(1);d(20)=-1;d(25)=c.stepLimit37;d(27:end)=service;
if x(1)>=112 && nnz(x(7+10*n:end-3)==0)<=16 && raw(end-5)==1
    next(1)=next(1)+1;d(2)=next(1);
end
end
