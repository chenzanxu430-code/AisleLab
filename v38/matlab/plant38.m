function y=plant38(x,u,c)
%PLANT38 Apply verified grants before advancing the original physical plant.
% A grant can start service, never preempt a busy station, bypass an outage,
% or leave a free station idle while its own queue has work.
n=c.n;grant=u(3+4*n:2+5*n);
assert(numel(u)==c.nu38 && all(grant==0 | grant==1),'Invalid grant command.');
R=reshape(x(7:6+10*n),n,10);ph=R(:,1);
assert(all(grant==0 | ph==4 | ph==7),'Grant requires a waiting robot.');
for phase=[4 7]
    col=4+(phase==7);locked=false(24,1);
    locked(R(ph==phase+1,col))=true;
    if phase==7 && c.disturb && x(1)>=72 && x(1)<112,locked(1:6)=true;end
    queue=ph==phase;chosen=queue & grant==1;stations=R(chosen,col);
    assert(~any(locked(stations)),'Occupied or unavailable station.');
    occupied=nnz(locked);locked(stations)=true;
    assert(nnz(locked)==occupied+nnz(chosen),'Conflicting grants.');
    assert(all(locked(R(queue,col))),'Available station left idle.');
    R(chosen,1)=phase+1;R(chosen,2)=8+3*(phase==7);
end
x(7:6+10*n)=R(:);
y=plant261(x,[u(1:2+4*n);u(end-6:end)],c);
end
