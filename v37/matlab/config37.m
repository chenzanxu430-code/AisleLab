function c=config37(n,seed,layout,pulse,method)
%CONFIG37 Freeze scenario, policy switches and computation limits.
here=fileparts(mfilename('fullpath'));root=fileparts(fileparts(here));
addpath(root,fullfile(root,'native'),fullfile(root,'upgrade','matlab'),here);
assert(n==128,'V37 evaluates the 128-robot fleet.');
method=char(method);
allowed={'Fixed35','Carry36','AdaptOnly37','FixedCap37','NoRush37','NoEnergy37','Main37'};
assert(any(strcmp(method,allowed)),'Unknown V37 method.');
c=config36(n,seed,layout,pulse,'Carry36');
c.mode=method;
c.early37=~any(strcmp(method,{'Fixed35','Carry36','AdaptOnly37'}));
c.rush37=c.early37 && ~strcmp(method,'NoRush37');
c.energy37=c.early37 && ~strcmp(method,'NoEnergy37');
c.fixed37=strcmp(method,'Fixed35');
c.adapt37=~any(strcmp(method,{'Fixed35','Carry36','FixedCap37'}));
if c.early37
    for k=8:8:24
        hard=min(c.toQC(:,1:k),[],2);
        proxy=inf(size(c.fromHome));
        for b=1:k
            best=min(c.toQC(:,1:k)+c.toPack(1:k,b)',[],2);
            proxy=min(proxy,2*(best-hard-6)+c.back(b,:));
        end
        c.proxy37{k/8}=proxy;
    end
end
% Fixed coefficients are shared by all layouts and release schedules.
c.p37=[260 1 0 80 -120 -180 0 -130 0 -45 600 125];
if ~c.rush37,c.p37([2 11])=0;end
if ~c.energy37,c.p37([5 6 8 10 12])=0;end
c.stepLimit37=800;c.branchLimit37=4;
% Fields 1:6 track eligibility, hits, saved, spent, misses and skips.
% The three predicted states occupy rows 7:nm36. Last fields track
% the number of simulated branches and whether reviews have stopped.
c.nm37=c.nm36+2;
c.fields37=[c.fields36 {'limitTicks','earlierTicks','laterTicks','finishGain',...
    'branchesUsed','stepsLeft','stopped'}];
c.nd37=numel(c.fields37);
end
