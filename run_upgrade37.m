function reports=run_upgrade37(windows)
%RUN_UPGRADE37 Simulate, save, reopen and verify the V37 closed loops.
%   reports=run_upgrade37;
%   reports=run_upgrade37([972037 3 1;972073 5 0]);
% Rows are [window, layout, burst]. The first compares both baselines and
% Main37. Each subsequent row builds another Main37 demonstration.
if nargin==0,windows=[972037 3 1;972073 5 0];end
assert(isnumeric(windows) && size(windows,2)==3 && ~isempty(windows));
assert(all(ismember(windows(:,3),[0 1])));
root=fileparts(mfilename('fullpath'));folder=fullfile(root,'v37','matlab');
addpath(root,fullfile(root,'native'),fullfile(root,'upgrade','matlab'),folder);
reports=validate37(128,windows(1,1),windows(1,2),logical(windows(1,3)));
for k=2:size(windows,1)
    reports(k+2)=validate37(128,windows(k,1),windows(k,2),logical(windows(k,3)),'Main37');
end
assert(isequal({reports(1:3).policy},{'Fixed35','Carry36','Main37'}));
for k=1:numel(reports)
    h=reports(k).host;s=reports(k).stats;
    assert(h.reopened && h.matchedStates && h.matchedCache && h.matchedDiagnostics);
    prefix=fullfile(folder,h.model);
    orders=readmatrix([prefix '_orders.csv']);D=readmatrix([prefix '_diagnostics.csv']);
    K=readmatrix([prefix '_kpis.csv']);
    assert(isfile([prefix '.slx']) && isfile([prefix '.json']));
    assert(isequal(size(orders),[192 8]) && isequal(orders(:,1),(1:192)'));
    assert(isequal(size(K),[h.samples 11]) && isequal(size(D),[h.samples h.diagnosticWidth]));
    assert(isequal(K(:,1),D(:,1)) && K(end,1)==s.clear);
    assert(K(end,3)==192 && K(end,5)==0 && abs(K(end,9)/192-s.wh)<1e-9);
    assert(all(orders(:,2)<=orders(:,4) & orders(:,4)<orders(:,8)));
    assert(size(unique(orders(:,4:5),'rows'),1)==192 && max(orders(:,8))==s.finish);
    lag=orders(:,8)-orders(:,2);
    ordinary=sort(lag(orders(:,3)==0));
    assert(abs(mean(lag(orders(:,3)==1))-s.rush)<1e-9);
    assert(ordinary(ceil(.95*end))==s.ordinary && ordinary(ceil(.99*end))==s.p99);
    assert(ordinary(end)==s.maximum);
    assert(sum(D(:,6)+D(:,7))==s.steps && s.steps<=s.stepLimit);
    assert(sum((D(:,6)>0)+(D(:,7)>0))==s.branches && s.branches<=s.branchLimit);
    assert(all(D(:,25)==s.stepLimit-cumsum(D(:,6)+D(:,7))));
    if k==1,common=orders(:,1:3);end
    if k<=3,assert(isequal(orders(:,1:3),common));end
end
fprintf('PASS 37 | %d reopened loops | %d verified samples | %d order records\n',...
    numel(reports),sum(arrayfun(@(p)p.host.samples,reports)),192*numel(reports));
end
