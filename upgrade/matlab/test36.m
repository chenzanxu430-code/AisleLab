function results=test36()
%TEST36 Independent matched runs and adversarial cache/budget checks.
%   addpath('upgrade/matlab'); results=test36;
% Tests modify isolated copies of controller memory only. These artificial
% probes neither contribute performance rows nor enter model initialization.
seeds=[972222 974230 974958]; layouts=[3 8 8];
for k=1:3
    seed=seeds(k); layout=layouts(k);
    f=case36(128,seed,layout,true,'Fixed35');
    old=case35(128,seed,layout,true,'Fixed35');
    assert(isequal(f.X,old.X) && isequal(f.K,old.K) && isequal(f.U,old.U));
    a=case36(128,seed,layout,true,'Cache36');
    b=case36(128,seed,layout,true,'Carry36');
    assert(isequal(a.K,f.K) && sameRows(a.X,f.X,1) && sameRows(a.U,f.U,6));
    assert(a.stats.hits==1 && a.stats.steps+a.stats.saved==f.stats.steps);
    assert(b.stats.steps<=f.stats.steps && b.stats.remaining==f.stats.steps-b.stats.steps);
    assert(b.stats.spent<=b.stats.saved && b.stats.saved==a.stats.saved);
    assert(all(b.diagnostics(14,:)<=b.diagnostics(11,:)));
    assert(all(b.diagnostics(14,:)<=b.diagnostics(12,:)));
    assert(all(b.diagnostics(14,:)<=b.diagnostics(13,:)));
    t=find(b.diagnostics(2,:)==2);
    assert(numel(t)==1);
    x=b.X(:,t); m=b.memory(:,t); c=b.c;
    % A ledger-only perturbation retains the hit. A one-joule change to
    % the cached vehicle charge or facility energy must trigger a full replay.
    ledger=m; ledger(6+c.nx-1)=ledger(6+c.nx-1)+1;
    [u,~,d]=control36(x,ledger,c);
    assert(d(4)==1 && isequal(u,b.U(:,t)));
    for field=[7+5*c.n c.nx]
        bad=m;bad(6+field)=bad(6+field)+1;
        [u,p,d]=control36(x,bad,c);
        assert(d(5)==1 && d(4)==0 && p(3)==0 && p(5)==1 && isequal(u,f.U(:,t)));
    end
    assert(isequal(b.memory(:,t),m));
    if k==1
        assert(isequal([f.stats.steps a.stats.steps b.stats.steps],[449 340 441]));
        assert(isequal([b.stats.finish b.stats.clear b.stats.spent b.stats.remaining],[201 227 101 8]));
        assert(isequal([b.X(4,end) b.X(end,end)],[2687100 2568768]));
        assert(isequal([f.X(4,end) f.X(end,end)],[2688346 2575104]));
        delta=b.X(7+10*c.n:end-3,end)-f.X(7+10*c.n:end-3,end);
        assert(isequal(find(delta),[107;124;134;137;191]));
        assert(isequal(delta(delta~=0),[-11;5;-5;-1;-2]));
        assert(~any(delta(c.rush~=0)) && max(delta)==5);
        t=find(b.diagnostics(2,:)==3); x=b.X(:,t);m=b.memory(:,t);
        assert(b.diagnostics(14,t)==1 && b.diagnostics(16,t)==5);
        % Either a stale checkpoint or an unaffordable default must skip
        % the extra review without even starting an A rollout.
        stale=m;stale(6+7+5*c.n)=stale(6+7+5*c.n)+1;
        tiny=m;tiny(3)=b.diagnostics(18,t)-x(1)-1;
        for z=[stale tiny]
            [u,p,d]=control36(x,z,c);
            assert(d(17)==1 && u(end-6)==0 && p(4)==0 && u(end-2)==1);
        end
    elseif k==2
        assert(isequal([f.stats.steps a.stats.steps b.stats.steps],[536 403 403]));
        assert(isequal(a.X,b.X) && isequal(a.U,b.U));
    else
        t=find(b.diagnostics(2,:)==3);x=b.X(:,t);m=b.memory(:,t);
        assert(b.diagnostics(11,t)==0 && b.stats.remaining==0 && b.stats.steps==626);
        % This branch is naturally too long. Isolate the cap boundary with
        % a synthetic credit amount and check the final permissible step.
        probe=m;probe(3)=1800;
        [~,~,d]=control36(x,probe,c);assert(d(11)==1 && d(6)>m(3));
        exact=d(6);
        for budget=[exact-1 exact]
            probe(3)=budget;
            [u,p,d]=control36(x,probe,c);
            assert(d(11)==(budget==exact) && u(end-6)==budget && p(4)==budget);
        end
    end
    results(k)=struct('seed',seed,'fixed',f.stats,'cache',a.stats,'carry',b.stats); %#ok<AGROW>
    fprintf('PASS %d | Fixed35 %d | Cache36 %d | Carry36 %d | credit left %d\n',...
        seed,f.stats.steps,a.stats.steps,b.stats.steps,b.stats.remaining);
end
end

function ok=sameRows(a,b,offset)
% Exclude the cost ledger only. Count, choices and price diagnostics must agree.
use=true(size(a,1),1);use(end-offset)=false;
ok=isequal(a(use,:),b(use,:));
end
