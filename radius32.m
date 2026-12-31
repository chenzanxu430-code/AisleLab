function [r,info]=radius32(n,seed,layout,pulse,mode)
%RADIUS32 Optional static warehouse selector. Extra windows are 952001..952181.
% Example: [r,info]=radius32(32,952001,3,true,'Radius32')
if nargin<1,n=32;end
if nargin<2,seed=952001;end
if nargin<3,layout=3;end
if nargin<4,pulse=true;end
if nargin<5,mode='Radius32';end
root=fileparts(mfilename('fullpath'));addpath(fullfile(root,'native'));
assert(ismember(n,[32 128]) && isscalar(pulse) && ismember(pulse,[0 1]));
valid=(seed>=932001 && seed<=933060) || (seed>=952001 && seed<=952181);
assert(valid,'Use a V32 primary or supplemental transaction window.');
geo=scene28(n,1,layout);[~,ids]=unique(geo.pick);
assert(numel(ids)==73);
if layout==4,ids=ids(1+mod(31*(0:72)'+17,73));end
if layout==5,ids=ids(1+mod(17*(0:72)'+29,73));end
sec=2*mean(min(geo.fromHome(ids,:),[],2));
actual=mode;
if strcmp(mode,'Radius32')
    actual='Fusion32';
    if n==32 && sec<24,actual='Adaptive31';end
end
info=struct('meanHomeSeconds',sec,'requested',mode,'selected',actual);
c=config261(n,seed,actual,mod(seed,2),[],layout);
if seed>=952001
    first=(seed-952001)*192;
    t=dlmread(fullfile(root,'extension','extra32.csv'),',',[first+1 0 first+192 8]);
    assert(all(t(:,1)==seed & t(:,3)==(1:192)') && all(diff(t(:,5))>=0));
    slots=ids(1+mod(t(:,6),73));c.retail=true;
    c.pick=geo.pick(slots);c.fromHome=geo.fromHome(slots,:);c.toQC=geo.toQC(slots,:);
    c.release=t(:,5);c.rush=t(:,9);c.kg=t(:,8);
    if isfield(c,'fusion'),c.radius32=min(c.fromHome,[],2);end
end
c.pulse=logical(pulse);
if pulse,c.release(c.release>=8 & c.release<52)=52;end
r=result261(c);z=audit261(r.K,r.X,r.c,r.U);
assert(z.finish==r.stats.finish && abs(z.whPerOrder-r.stats.wh)<1e-9);
end
