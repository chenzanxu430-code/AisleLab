function report = recheck_saved35
% Reopen both saved SLX files. Fail on missing blocks or log mismatches.
root = fileparts(mfilename('fullpath'));
addpath(root,fullfile(root,'native'));
cases = {'Neural35','Fixed35'};
for k = 1:2
    policy = cases{k};
    mdl = ['Aisle35_' policy '_L8_N128_S974958_D0'];
    file = fullfile(root,[mdl '.slx']);
    assert(isfile(file),'Missing SLX file: %s',file);
    if bdIsLoaded(mdl)
        assert(strcmp(get_param(mdl,'FileName'),file) && strcmp(get_param(mdl,'Dirty'),'off'),...
            'Keep your edits. Save and close the other model first.');
        close_system(mdl,0);
    end
    load_system(file);
    assert(strcmpi(get_param(mdl,'SimulationMode'),'normal'));
    ref = case35(128,974958,8,true,policy);
    out = sim(mdl);
    v = check_logs261(out.get('t261'),out.get('states261'),out.get('actions261'),...
        out.get('kpis261'),ref.X,ref.U,ref.K);
    a = audit261(v.kpis,v.states.',ref.c,v.actions.');
    used = v.states(end,[ref.c.nx-2 ref.c.nx-1]);
    assert(isequal(used,[ref.stats.reviews ref.stats.steps]) && a.jobs==192);
    report(k)=struct('model',mdl,'policy',policy,'version',version,'mode','normal',...
        'samples',v.samples,'states',v.nStates,'actions',v.nActions,'indicators',size(v.kpis,2),...
        'matchedStates',v.stateMatch,'maxActionError',v.maxActionError,'maxKpiError',v.maxKpiError,...
        'reviews',used(1),'branchSteps',used(2),'orders',a.jobs,'finalTick',v.kpis(end,1),...
        'lastDelivery',a.finish,'WhPerOrder',a.whPerOrder);
    fprintf('REOPEN PASS %s | %d samples | max errors %.3g %.3g | %d reviews | %d branch steps\n',...
        policy,v.samples,v.maxActionError,v.maxKpiError,used(1),used(2));
end
file = fullfile(root,'reopened35.json');
if isfile(file), file=[tempname(root) '.json']; end
fid=fopen(file,'wt');assert(fid>=0);cleanup=onCleanup(@()fclose(fid));
fprintf(fid,'%s\n',jsonencode(report));
fprintf('Both saved models verified. Report: %s\n',file);
end
