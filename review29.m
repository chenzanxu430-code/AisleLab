function d=review29(r,tick)
%REVIEW29 Rebuild a submitted batch from its pre-dispatch state.
% For a charged review, replay each arm independently through final return.
c=r.c;assert(isfield(c,'net29') && isempty(c.bms));
k=tick+1;assert(tick==fix(tick) && k>0 && k<size(r.X,2));
x=r.X(:,k);[u,d]=control261(x,c);
assert(~isempty(d),'Choose a tick with a real dispatch');
assert(isequal(r.U(:,k),u) && isequal(plant261(x,u,c),r.X(:,k+1)));
d.executed=d.A;if d.usedB,d.executed=d.B;end
if ~isempty(d.trial)
    plans={d.A,d.B};references={d.trial.A,d.trial.B};c.mode='Direct29';
    for h=1:2
        Y=zeros(c.n,4);M=plans{h};Y(M(:,2),:)=[M(:,[1 3 4]) h*ones(size(M,1),1)];
        cmd=[u(1:2);Y(:);zeros(7,1)];
        z=plant261(x,cmd,c);steps=1;
        while true
            v=kpi261(z,c);
            if v(3)==c.J && v(5)==0,break;end
            assert(steps<1800);z=plant261(z,control261(z,c),c);steps=steps+1;
        end
        assert(isequal(summary261(z,c),references{h}));
        d.lengths(h)=steps;
    end
    assert(sum(d.lengths)==u(end-6) && d.trial.takeA==~d.usedB);
    a=d.trial.A;b=d.trial.B;
    assert(d.trial.takeA==(a.rate>=b.rate && a.wh<=b.wh && a.rush<=b.rush && ...
        a.ordinary<=b.ordinary && a.utility>b.utility+1e-8));
end
if nargout==0
    fprintf('Tick %d | pending %d | stations %d | simulation ticks %d\n',tick,d.pending,d.capacity,u(end-6));
    fprintf('Bids   return %.3f | long jobs %.3f | age %.3f | future slots %.3f\n',d.prices(1:4));
    fprintf('Prices loaded %.3f | return %.3f | queue %.3f | overlap %.3f | rush %.3f | drain %.3f\n',d.prices(5:10));
    fprintf('Robot    Order    QC    Packing\n');
    fprintf('%5d %8d %5d %9d\n',d.executed(:,[2 1 3 4])');
end
end
