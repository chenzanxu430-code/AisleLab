function proof = check_fixed35(r)
% Optional second run using the same scenario and the review-enabled policy.
assert(strcmp(r.proof.host,'Simulink normal mode verified'));
c=r.checked.c;
assert(strcmp(c.mode,'Fixed35'));
[mdl,~,~,v]=build_aisle261(c);
check_logs261(v.time,v.states,v.actions,v.kpis,r.checked.X,r.checked.U,r.checked.K);
audit261(v.kpis,v.states.',c,v.actions.');
assert(v.reviews==r.checked.stats.reviews && v.branchSteps==r.checked.stats.steps);
proof=struct('policy',c.mode,'model',mdl,'seed',c.seed,'samples',v.samples,...
    'reviews',v.reviews,'branchSteps',v.branchSteps,'host','Simulink normal mode verified');
folder=tempname(r.folder);
[ok,msg]=mkdir(folder);assert(ok,'%s',msg);
writematrix(v.kpis,fullfile(folder,'fixed35-kpis.csv'));
f=fopen(fullfile(folder,'fixed35.json'),'wt');assert(f>=0);
cleanup=onCleanup(@()fclose(f));
fprintf(f,'%s\n',jsonencode(proof));
fprintf('Fixed35 verified. Evidence: %s\n',folder);
open_system(mdl);
end
