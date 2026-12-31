function c=config38(n,seed,layout,pulse,method)
%CONFIG38 Freeze the common inputs before choosing a scheduling policy.
here=fileparts(mfilename('fullpath'));root=fileparts(fileparts(here));
addpath(root,fullfile(root,'native'),fullfile(root,'upgrade','matlab'),...
    fullfile(root,'v37','matlab'),here);
method=char(method);
direct={'Main38','NoReview38','NoGuard38','NoRoute38','Fixed38'};
allowed=[{'Carry36','Main37'} direct];
assert(any(strcmp(method,allowed)),'Unknown V38 method.');
reference=method;
if any(strcmp(method,direct)),reference='Main37';end
c=config37(n,seed,layout,pulse,reference);
c.mode=method;c.new38=any(strcmp(method,direct));
c.guard38=c.new38 && ~any(strcmp(method,{'NoReview38','NoGuard38'}));
c.route38=c.new38 && ~any(strcmp(method,{'NoReview38','NoRoute38'}));
c.fixed38=strcmp(method,'Fixed38');
c.nu38=c.nu+n;
if c.new38,c.nm38=n+8;else,c.nm38=c.nm37+n;end
if c.route38,c.window38=70;else,c.window38=600;end
c.T38=11;c.R38=300;c.Y38=1;
c.fields38=[c.fields37 {'queueQC','queuePack','grantQC','grantPack',...
    'peakQC','peakPack','changedQC','changedPack'}];
c.nd38=numel(c.fields38);
end
