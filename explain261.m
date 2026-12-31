function e=explain261(r,tick)
%EXPLAIN261 At one scored proposal, force A and B independently, then resume
% the recorded policy under the same external events through fleet return.
% Unlike online Review, this retrospective test can see the events that occurred.
if nargin<1, r=result261();end
c=r.c;assert(any(strcmp(c.mode,{'Joint','Learn27'})),'Pass a Joint or Learn27 run.');
addpath(fullfile(fileparts(mfilename('fullpath')),'native'));
if nargin<2 || isempty(tick)
    ix=find(r.U(end-5,:)>0 & r.U(end-2,:)>0);
    if isempty(ix),ix=find(r.U(end-5,:)>0);end
    assert(~isempty(ix),'There is no comparison in this trace.');
    [~,k]=min(abs(ix-1-.44*r.K(end,1)));tick=ix(k)-1;
end
idx=tick+1;assert(isscalar(tick)&&tick==floor(tick)&&tick>=0 && idx<=size(r.X,2) && ...
    r.U(end-5,idx)==1,'Choose an enabled comparison on the decision timeline.');
x=r.X(:,idx);z=observe261(x,c);
a=c;a.mode='Rule'; b=c;b.mode='Flow';
ua=control261(z,a);ub=control261(z,b);
assert(all([ua(end-5) ub(end-5)]==1) && ua(end-2)==0 && ub(end-2)==1);
assert(isequal(ua(end-5:end-3),ub(end-5:end-3)));
selected=logical(r.U(end-2,idx));candidates=[ua ub];
assert(isequal(candidates(1:end-6,1+selected),r.U(1:end-6,idx)) && isequal(control261(z,c),r.U(:,idx)),'Recorded action cannot be reproduced.');
out=cell(1,2);
for k=1:2
    y=plant261(z,candidates(:,k),c);
    for step=1:4000
        if k==1+selected
            assert(isequal(y,r.X(:,idx+step)),'Factual state drift after the intervention.');
        end
        row=kpi261(y,c);
        if row(3)==c.J && row(5)==0,break;end
        fresh=observe261(y,c);cmd=control261(fresh,c);
        if k==1+selected
            assert(isequal(cmd,r.U(:,idx+step)),'Factual command drift after the intervention.');
        end
        y=plant261(fresh,cmd,c);
    end
    assert(row(3)==c.J && row(5)==0,'Suffix timeout.');
    out{k}=summary261(y,c);
end
assert(isequal(out{1+selected}.utility,r.stats.utility),'Factual utility mismatch.');
opt=reshape(ua(3:2+4*c.n),c.n,4);alt=reshape(ub(3:2+4*c.n),c.n,4);
ids=find(opt(:,1)>0);assert(isequal(ids,find(alt(:,1)>0)));
e=struct('tick',tick,'before',sum(x(7+10*c.n:end-3)~=0),'score',r.U(end-4,idx),'h26',ua(end-4), ...
   'spread',r.U(end-3,idx),'selectedB',selected,'A',out{1},'B',out{2},...
   'assignments',[ids opt(ids,1:3) alt(ids,1:3)],'delta',out{2}.utility-out{1}.utility);
e.regret=max(0,(1-2*selected)*e.delta);
if ~nargout
    names='AB';fprintf('Tick %d | policy score %+.5f | chose %s | observed U(B)-U(A) %+.5f | loss %.4f\n',...
        tick,e.score,names(selected+1),e.delta,e.regret);
    fprintf(' AMR     A: job QC pack     B: job QC pack\n');
    fprintf('%4d      %4d %2d %4d       %4d %2d %4d\n',e.assignments');
end
end
