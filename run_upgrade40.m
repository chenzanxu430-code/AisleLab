function reports=run_upgrade40(windows)
%RUN_UPGRADE40 Simulate, save, reopen and verify the V40 closed loops.
%   reports=run_upgrade40;
%   reports=run_upgrade40([974125 8 0;974189 5 0;972128 8 1]);
% Rows are [window, layout, burst]. The first compares three baselines and
% Main40. Each subsequent row builds another Main40 demonstration.
if nargin==0,windows=[974125 8 0;974189 5 0;972128 8 1];end
assert(isnumeric(windows) && size(windows,2)==3 && ~isempty(windows));
assert(all(ismember(windows(:,3),[0 1])));
root=fileparts(mfilename('fullpath'));folder=fullfile(root,'v40','matlab');
addpath(root,fullfile(root,'native'),fullfile(root,'upgrade','matlab'),fullfile(root,'v37','matlab'),fullfile(root,'v38','matlab'),fullfile(root,'v39','matlab'),folder);
reports=validate40(128,windows(1,1),windows(1,2),logical(windows(1,3)));
for k=2:size(windows,1)
    reports(k+3)=validate40(128,windows(k,1),windows(k,2),logical(windows(k,3)),'Main40');
end
assert(isequal({reports(1:4).policy},{'Main38','Main39','Fixed39','Main40'}));
for k=1:numel(reports)
    h=reports(k).host;s=reports(k).stats;
    assert(h.reopened && h.matchedStates && h.matchedCache && h.matchedDiagnostics);
    prefix=fullfile(folder,h.model);
    orders=readmatrix([prefix '_orders.csv']);D=readmatrix([prefix '_diagnostics.csv']);
    K=readmatrix([prefix '_kpis.csv']);
    assert(isfile([prefix '.slx']) && isfile([prefix '.json']));
    assert(isequal(size(orders),[192 17]) && isequal(orders(:,1),(1:192)'));
    assert(isequal(size(K),[h.samples 11]) && isequal(size(D),[h.samples h.diagnosticWidth]));
    assert(isequal(K(:,1),D(:,1)) && K(end,1)==s.clear);
    assert(K(end,3)==192 && K(end,5)==0 && abs(K(end,9)/192-s.wh)<1e-9);
    assert(all(orders(:,2)<=orders(:,4) & orders(:,4)<orders(:,8)));
    assert(size(unique(orders(:,4:5),'rows'),1)==192 && max(orders(:,8))==s.finish);
    assert(all(orders(:,14)+8==orders(:,8)) && all(orders(:,16:17)>=0,'all'));
    assert(isequal(orders(:,[11 13])-orders(:,[10 12]),orders(:,16:17)));
    assert(all(max(orders(:,16:17),[],1)==max(D(:,31:32),[],1)));
    assert(isequal(sum(orders(:,16:17),1),sum(D(:,27:28)-D(:,29:30),1)));
    if strcmp(reports(k).policy,'Main40'),assert(~any(D(:,3)) && all(D(:,25)==s.stepLimit));end
    lag=orders(:,8)-orders(:,2);
    ordinary=sort(lag(orders(:,3)==0));
    assert(abs(mean(lag(orders(:,3)==1))-s.rush)<1e-9);
    assert(ordinary(ceil(.95*end))==s.ordinary && ordinary(ceil(.99*end))==s.p99);
    assert(ordinary(end)==s.maximum);
    assert(sum(D(:,6)+D(:,7))==s.steps && s.steps<=s.stepLimit);
    assert(sum((D(:,6)>0)+(D(:,7)>0))==s.branches && s.branches<=s.branchLimit);
    assert(all(D(:,25)==s.stepLimit-cumsum(D(:,6)+D(:,7))));
    if k==1,common=orders(:,1:3);end
    if k<=4,assert(isequal(orders(:,1:3),common));end
end
fprintf('PASS 40 | %d reopened loops | %d verified samples | %d order records\n',...
    numel(reports),sum(arrayfun(@(p)p.host.samples,reports)),192*numel(reports));
end
