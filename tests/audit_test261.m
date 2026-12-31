function tests=audit_test261(K,X,c,U)
%AUDIT_TEST261 Mutate independent copies. No corrupt data is written to disk.
%   With no arguments, run a new simulation with a dock measurement and a
%   packing outage. Alternatively, pass an existing complete trace.
root=fileparts(fileparts(mfilename('fullpath')));
oldPath=path; restore=onCleanup(@() path(oldPath)); %#ok<NASGU>
addpath(root,fullfile(root,'native'));
if nargin==0
    [K,X,c,U]=aisle261(32,1,'Review',true,[0 1 10]);
end
a=audit261(K,X,c,U);
assert(a.jobs==c.J && a.samples==size(K,1) && abs(a.wh-K(end,9))<1e-8);
assert(a.finish==K(end,11) && a.minSOC==min(K(:,8)));
n=c.n; P=X(7:6+n,:); cmd=U(3:2+n,:); job0=6+10*n;
names={};
k=K; k(1,3)=1; reject('future shipment',k,X,c,U);
x=X; x(1,2)=2; reject('skipped clock',K,x,c,U);
x=X; x(end,3)=x(end,3)+1; reject('facility joules',K,x,c,U);
x=X; x(4,4)=x(4,4)-1; reject('vehicle joules',K,x,c,U);
x=X; x(7+5*n,2)=x(7+5*n,2)+1; reject('battery imbalance',K,x,c,U);
x=X; x(job0+1,end)=0; reject('lost shipment',K,x,c,U);
x=X; j=find(x(job0+1,:)>0,1);
x(job0+1,j:end)=x(job0+1,j:end)-1; reject('short belt',K,x,c,U);
u=U; u(2,end)=u(2,end)+1; reject('terminal capacity feedback',K,X,c,u);
u=U; u(end-5,1)=2; reject('early review',K,X,c,u);
[i,t]=find(cmd>0);
u=U; u(2+i(end),t(end))=cmd(i(1),t(1)); reject('duplicate order',K,X,c,u);
u=U; u(2+n+i(1),t(1))=u(1,t(1))+1; reject('unavailable station',K,X,c,u);
d=c; d.release(cmd(i(1),t(1)))=t(1); reject('unreleased order',K,X,d,U);
[i,t]=find(P>0 & P<10,1);
d=c; d.bms(end+1,:)=[2*(t-1) i 80]; reject('BMS away from dock',K,X,d,U);
% Double-book actual active service slots, without changing aggregate KPIs.
for phase=[5 8]
    j=find(sum(P==phase,1)>=2,1);
    if ~isempty(j)
        ids=find(P(:,j)==phase,2); index=6+(3+(phase==8))*n+ids;
        x=X; x(index(2),j)=x(index(1),j);
        reject(sprintf('station clash in phase %d',phase),K,x,c,U);
    end
end
if a.pausedTicks>0
    d=c; d.disturb=false; reject('missing outage',K,X,d,U);
end
if ~isempty(c.bms) && c.bms(1,1)==0
    d=c; d.bms(1,3)=10+80*(c.bms(1,3)<50);
    reject('tampered BMS reading',K,X,d,U);
end
tests=struct('count',numel(names),'rejected',{names},'reference',a);
fprintf('PASS independent service audit | %d injected faults rejected\n',tests.count);

function reject(label,k,x,model,u)
    try
        audit261(k,x,model,u);
    catch ex
        if strcmp(ex.identifier,'Aisle261:Audit')
            names{end+1}=label;
            return
        end
        rethrow(ex);
    end
    error('Aisle261:MissedFault','Uncaught fault: %s',label);
end
end
