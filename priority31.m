function r=priority31(n,seed,layout,pulse,mode,later)
%PRIORITY31 Standalone post-primary profile on the same controller.
% Five arguments default to Priority31 on the later transaction segment.
% priority31(128,912004,3,true,'Adaptive31',true) uses the frozen default.
if nargin<1,n=128;end
if nargin<2,seed=912004;end
if nargin<3,layout=3;end
if nargin<4,pulse=true;end
if nargin<5,mode='Priority31';end
if nargin<6,later=true;end
root=fileparts(mfilename('fullpath'));addpath(fullfile(root,'native'));
assert(any(strcmp(mode,{'Priority31','Adaptive31','Dynamic30'})));
if strcmp(mode,'Priority31')
    c=config261(n,seed,'Adaptive31',mod(seed,2),[],layout);
    model=jsondecode(fileread(fullfile(root,'extension','priority.json')));
    c.mode=mode;c.net31=model.weights(1+(n==128),:)';
    c.coef31=round(1000*c.net31(67:72));c.net30=c.net31(1:66);
    [a,b,d,e]=ndgrid(0:1,0:8,0:8,0:8);
    c.table31=prices30(c.net30,[a(:) b(:)/8 d(:)/8 e(:)/8],'Dynamic30');
else
    c=config261(n,seed,mode,mod(seed,2),[],layout);
end
if later
    assert(seed>=912001 && seed<=912299 && seed~=912024);
    j=192*(seed-912001-(seed>912024));
    t=dlmread(fullfile(root,'extension','later31.csv'),',',[j+1 0 j+192 8]);
    assert(all(t(:,1)==seed & t(:,3)==(1:192)'));
    geo=scene28(n,1,layout);
    [~,ids]=unique(geo.pick);assert(numel(ids)==73);
    if layout==4,ids=ids(1+mod(31*(0:72)'+17,73));end
    w=ids(1+mod(t(:,6),73));
    c.pick=geo.pick(w);c.fromHome=geo.fromHome(w,:);c.toQC=geo.toQC(w,:);
    c.release=t(:,5);c.kg=t(:,8);c.rush=t(:,9);
end
c.pulse=logical(pulse);c.later=logical(later);
if pulse,c.release(c.release>=8 & c.release<52)=52;end
r=result261(c);a=audit261(r.K,r.X,c,r.U);
assert(a.jobs==192 && a.finish==r.stats.finish && abs(a.whPerOrder-r.stats.wh)<1e-8);
end
