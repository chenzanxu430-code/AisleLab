function reports = run_upgrade36
%RUN_UPGRADE36 Compare an unchanged baseline, reuse, and a third review.
% A fresh model is created for each run. Existing models are preserved.
root=fileparts(mfilename('fullpath'));
folder=fullfile(root,'upgrade','matlab');
addpath(root,fullfile(root,'native'),folder);
reference=case35(128,972222,3,true,'Fixed35');
reports(1)=validate36(128,972222,3,true,'Fixed35');
reports(2)=validate36(128,972222,3,true,'Cache36');
reports(3)=validate36(128,972222,3,true,'Carry36');
reports(4)=validate36(128,974230,8,true,'Carry36');
assert(isequal([reports.seed],[972222 972222 972222 974230]));
assert(isequal(arrayfun(@(r)r.stats.steps,reports),[449 340 441 403]));
assert(isequal(arrayfun(@(r)r.stats.finish,reports),[208 208 201 202]));
assert(isequal(arrayfun(@(r)r.stats.spent,reports),[0 0 101 0]));
assert(isequal(arrayfun(@(r)r.stats.remaining,reports),[0 109 8 133]));
for k=1:4
    stem=reports(k).host.model;
    assert(reports(k).host.reopened && reports(k).host.matchedCache);
    T=readmatrix(fullfile(folder,[stem '_orders.csv']));
    assert(size(T,1)==192 && isequal(T(:,1),(1:192)'));
    if k<=2
        ref=reference;
    elseif k==4
        ref=case35(128,974230,8,true,'Fixed35');
    end
    if k~=3
        K=readmatrix(fullfile(folder,[stem '_kpis.csv']));
        assert(isequal(size(K),size(ref.K)) && max(abs(K(:)-ref.K(:)))<1e-8);
        assert(isequal(T(:,8),ref.X(7+10*ref.c.n:end-3,end)));
    else
        dt=T(:,8)-reference.X(7+10*reference.c.n:end-3,end);
        assert(nnz(dt<0)==4 && nnz(dt>0)==1 && max(dt)==5);
        assert(all(dt(T(:,3)==1)<=0));
    end
end
fprintf('PASS 36 | four closed loops | one switch saves 14 s at the last exit\n');
end
