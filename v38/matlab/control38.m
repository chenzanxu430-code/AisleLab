function [u,next,d]=control38(x,memory,c)
%CONTROL38 One dispatch vector and one grant per available occupied queue.
% The first six counters and the last two budget fields retain their V37
% meaning. The middle starts with one wait clock per robot in both paths.
n=c.n;idx=7:6+n;wait=memory(idx);
if c.new38
    raw=proposal38(x,c);
    d=zeros(c.nd37,1);d(1)=x(1);d(20)=-1;d(25)=c.stepLimit37;
    ledger=[memory(1:6);memory(end-1:end)];
    if x(1)>=112 && nnz(x(7+10*n:end-3)==0)<=16 && raw(end-5)==1
        ledger(1)=ledger(1)+1;d(2)=ledger(1);
    end
else
    [raw,ledger,d]=control37(x,[memory(1:6);memory(7+n:end)],c);
end
[grant,clocks,service]=grant38(x,wait,c);
next=[ledger(1:6);clocks;ledger(7:end)];
u=[raw(1:2+4*n);grant;raw(end-6:end)];
d=[d;service];
end
