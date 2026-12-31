function report = validate_entry35
%VALIDATE_ENTRY35 Verify the archived pair, then build and reload two more.
% From the project root in a clean MATLAB + Simulink session
%   report = validate_entry35;
%   open_system(report(4).model)
% This test writes new models beside build_aisle261 and never replaces one.
root = fileparts(mfilename('fullpath'));
addpath(root,fullfile(root,'demo'),fullfile(root,'native'));
report = recheck_saved35;
[~,traces] = run_cases35;
for k = 1:2
    policy = report(k).policy;
    r = case35(128,974230,8,true,policy);
    [mdl,~,~,built] = build_aisle261(r.c);
    close_system(mdl,0);
    load_system(built.file);
    assert(strcmpi(get_param(mdl,'SimulationMode'),'normal'));
    out = sim(mdl);
    v = check_logs261(out.get('t261'),out.get('states261'),out.get('actions261'),...
        out.get('kpis261'),r.X,r.U,r.K);
    a = audit261(v.kpis,v.states.',r.c,v.actions.');
    spent = v.states(end,[r.c.nx-2 r.c.nx-1]);
    assert(isequal(spent,[r.stats.reviews r.stats.steps]) && a.jobs==192);
    replay = r;
    replay.X = v.states.'; replay.U = v.actions.'; replay.K = v.kpis;
    z = trace35(replay);
    assert(isequal(z.jobs,traces(2).(policy).jobs));
    assert(a.finish==202 && v.samples==252);
    if k==2
        assert(isequal(z.overrideTicks,116) && z.jobs(192).robot==112 && z.jobs(192).delivered==172);
    else
        assert(isempty(z.overrideTicks) && z.jobs(192).robot==94 && z.jobs(192).delivered==202);
    end
    report(k+2)=struct('model',mdl,'policy',policy,'version',version,'mode','normal',...
        'samples',v.samples,'states',v.nStates,'actions',v.nActions,'indicators',size(v.kpis,2),...
        'matchedStates',v.stateMatch,'maxActionError',v.maxActionError,'maxKpiError',v.maxKpiError,...
        'reviews',spent(1),'branchSteps',spent(2),'orders',a.jobs,'finalTick',v.kpis(end,1),...
        'lastDelivery',a.finish,'WhPerOrder',a.whPerOrder);
    fprintf('REOPEN PASS %s | job 192 | robot %d | exit tick %d\n',mdl,z.jobs(192).robot,z.jobs(192).delivered);
end
file = fullfile(root,'validation35.json');
if isfile(file), file = [tempname(root) '.json']; end
fid=fopen(file,'wt'); assert(fid>=0); cleanup=onCleanup(@()fclose(fid));
fprintf(fid,'%s\n',jsonencode(report));
fprintf('Four closed-loop checks passed. Report saved in %s\n',file);
end
