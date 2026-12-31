function [r,info]=case35(n,seed,layout,pulse,method)
%CASE35 Native run for any of the ten frozen comparisons, including ablations.
% [r,info]=case35(32,972001,4,true,'Neural34')
if nargin<1,n=32;end
if nargin<2,seed=972001;end
if nargin<3,layout=4;end
if nargin<4,pulse=true;end
if nargin<5,method='Neural35';end
assert(isscalar(pulse) && ismember(pulse,[0 1]) && isscalar(seed) && seed>=972001 && seed<=974958);
method=char(method);
methods={'Neural34','Fixed34','Hard34','Neural35','Fixed35','Bias35','Static35','NoTail35','NoPrice35','Hard35'};
assert(any(strcmp(method,methods)));
root=fileparts(mfilename('fullpath'));addpath(fullfile(root,'native'));
c=config261(n,seed,method,outage34(seed),[],layout);
c.mode=method;c.pulse=logical(pulse);
if pulse,c.release(c.release>=8 & c.release<52)=52;end
r=result261(c);a=audit261(r.K,r.X,c,r.U);
assert(a.jobs==192 && a.finish==r.stats.finish && abs(a.whPerOrder-r.stats.wh)<1e-8);
info=struct('ticks',[],'levels',[],'method',method,'secondsPerTick',2,'audit',a);
if isfield(c,'net33') && nargout>1
    for i=find(any(r.U(3:2+n,:)>0,1))
        [u,d]=control261(r.X(:,i),c);assert(isequal(u,r.U(:,i)));
        info.ticks(end+1)=i-1;info.levels(end+1)=d.level33;
    end
end
end
