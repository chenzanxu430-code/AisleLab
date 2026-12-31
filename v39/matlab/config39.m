function c=config39(n,seed,layout,pulse,method)
%CONFIG39 The direct policy reuses V38 station clocks and the V35 plant.
here=fileparts(mfilename('fullpath'));root=fileparts(fileparts(here));
addpath(root,fullfile(root,'native'),fullfile(root,'upgrade','matlab'),...
    fullfile(root,'v37','matlab'),fullfile(root,'v38','matlab'),here);
method=char(method);
direct={'Main39','NoPool39','NoMatch39','NoRoute39','Fixed39'};
assert(any(strcmp(method,[{'Carry36','Main37','Main38','Fixed38'} direct])),'Unknown V39 policy.');
new=any(strcmp(method,direct));
if new,reference='Fixed38';else,reference=method;end
c=config38(n,seed,layout,pulse,reference);
c.mode=method;c.new39=new;
if ~new,return;end
f=struct('fixed',strcmp(method,'Fixed39'),'pool',~strcmp(method,'NoPool39'),...
    'match',~strcmp(method,'NoMatch39'),'route',~strcmp(method,'NoRoute39'));
f.T=50;f.C=4;f.S=5;f.B=0;f.W=260;f.H=0;f.A=15;f.Q=4800;
f.R=0;f.E=-150;f.I=0;f.M=0;f.N=-95;f.L=0;f.O=250;f.Y=145;
f.Z=250;f.U=0;f.V=-30;f.D=35;f.F=0;f.G=0;f.X=110;f.Jq=0;
f.Kb=2;f.Rush=20000;f.Wt=0;f.Far=-200;f.Adv=-255;f.Protect=150;f.Bias=0;f.G2=0;
f.H2=135;
c.rule39=f;
end
