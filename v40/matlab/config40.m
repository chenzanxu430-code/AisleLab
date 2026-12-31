function c=config40(n,seed,layout,pulse,method)
%CONFIG40 Share the plant, motor accounting and grant clocks across policies.
here=fileparts(mfilename('fullpath'));root=fileparts(fileparts(here));
addpath(root,fullfile(root,'native'),fullfile(root,'upgrade','matlab'),...
    fullfile(root,'v37','matlab'),fullfile(root,'v38','matlab'),...
    fullfile(root,'v39','matlab'),here);
method=char(method);
direct={'Main40','NoGroup40','NoSlack40','NoRoute40','NoFast40'};
assert(any(strcmp(method,[{'Carry36','Main38','Main39','Fixed39'} direct])),'Unknown V40 policy.');
is40=any(strcmp(method,direct));
if is40,reference='Main39';else,reference=method;end
c=config39(n,seed,layout,pulse,reference);
c.mode=method;c.new40=is40;
if ~is40,return;end
f=struct('group',~strcmp(method,'NoGroup40'),'slack',~strcmp(method,'NoSlack40'),...
    'route',~strcmp(method,'NoRoute40'));
f.Group=2000;f.Same=13500;f.Cap=5;f.To=108;
f.E=240;f.Brake=-200;f.T=50;f.C=1;f.S=1;
if f.route
    c.rule39.Z=570;c.rule39.H2=15;
end
c.rule40=f;
end
