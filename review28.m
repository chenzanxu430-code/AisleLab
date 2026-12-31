function e=review28(r,tick)
%REVIEW28 Reconstruct one reviewed batch and compare its two continuations.
% Scores and deltas use different orientations for clarity. score is B-A,
% whereas delta is the realized utility gain from replacing Flow with A.
c=r.c;assert(any(strcmp(c.mode,{'Fixed28','Verify28'})));
assert(isempty(c.bms),'Use the deterministic test fixture without live sensor input.');
if nargin<2
    k=find(r.U(end-5,:)==2 & r.U(end-2,:)==0,1);
    if isempty(k),k=find(r.U(end-5,:)==2,1);end
    assert(~isempty(k),'No review recorded for this run.');tick=k-1;
end
k=tick+1;
assert(k==fix(k) && k>=1 && k<=size(r.X,2) && r.U(end-5,k)==2);
x=r.X(:,k);
[u,e]=control261(x,c);assert(isequal(u,r.U(:,k)));
assert(isequal(plant261(x,u,c),r.X(:,k+1)));
plan=e.trial; a=c;a.mode='Rule';b=c;b.mode='Flow';
% Independently replay both alternatives with the standard full Flow
% controller including shadow scoring. Count ticks through return.
branches={a,b};reference={plan.A,plan.B};
for l=1:2
    z=plant261(x,control261(x,branches{l}),c);j=1;
    while true
        row=kpi261(z,b);
        if row(3)==b.J && row(5)==0,break;end
        assert(j<1800);
        z=plant261(z,control261(z,b),b);j=j+1;
    end
    steps(l)=j; %#ok<AGROW>
    assert(isequal(summary261(z,b),reference{l}),'Branch outcome mismatch.');
end
assert(sum(steps)==plan.steps && plan.takeA==(u(end-2)==0));
e.branchLengths=steps;
e.difference=[plan.A.rate-plan.B.rate plan.A.wh-plan.B.wh ...
              2*(plan.A.rush-plan.B.rush) 2*(plan.A.ordinary-plan.B.ordinary)];
e.changeUnits='A minus B | orders per 100 ticks, Wh per order, urgent seconds, ordinary P95 seconds';
if nargout==0
    fprintf('Tick %d | review priority %.3f | measured U(A)-U(B) %+.4f | selected A %d\n', ...
        tick,e.priority,plan.delta,plan.takeA);
    fprintf('Change from B to A | rate %+.4f, energy %+.4f, urgent %+.3f s, P95 %+.1f s\n',e.difference);
    fprintf('AMR       A job   QC pack        B job   QC pack\n');
    fprintf('%3d          %3d   %2d  %2d          %3d   %2d  %2d\n',[e.A(:,2) e.A(:,[1 3 4]) e.B(:,[1 3 4])]');
end
end
