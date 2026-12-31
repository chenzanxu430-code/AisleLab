function checks=test37()
%TEST37 Probe the delay guard, the branch ledger and a stale checkpoint.
% Tiny artificial budgets here never enter benchmark or model runs.
guardTests;
b=case37(128,972222,3,true,'AdaptOnly37');
assert(isequal([b.stats.finish b.stats.clear b.stats.steps b.stats.branches],[201 227 441 4]));
assert(b.stats.limitTicks==12 && b.stats.admitted==1);
assert(isequal([b.stats.vehicleJ b.stats.facilityJ],[2687100 2568768]));
old=case36(128,972222,3,true,'Carry36');
assert(isequal(b.X,old.X) && isequal(b.U,old.U) && isequal(b.K,old.K));
c=b.c;
for i=1:3
    k=find(b.diagnostics(2,:)==i);assert(numel(k)==1);
    x=b.X(:,k);memory=b.memory(:,k);reference=b.diagnostics(:,k);
    [u,m,d]=control37(x,memory,c);
    assert(isequal(m,b.memory(:,k+1)) && isequal(d,reference) && isequal(u,b.U(:,k)));
    if i>1
        % Changing a single joule in the stored state invalidates reuse.
        invalid=memory;id=6+7+5*c.n;invalid(id)=invalid(id)+1;
        [u,m,d]=control37(x,invalid,c);
        assert(d(5)==1 && d(4)==0 && m(5)==memory(5)+1);
        if i==2
            assert(d(7)==109 && m(3)==0 && d(24)==4 && d(14)==1);
        else
            assert(d(17)==1 && u(end-6)==0 && m(4)==0 && u(end-2)==1);
        end
    end
    if i<3
        % Exhaust the budget on B or A. Neither may commit a partial plan.
        local=c;local.stepLimit37=x(end-1)+4;
        [u,m,d]=control37(x,memory,local);
        assert(u(end-6)==4 && u(end-2)==1 && d(11)==0 && d(14)==0);
        assert(m(end)==1 && d(25)==0 && d(26)==1);
        assert(d(6)==4*(i==2) && d(7)==4*(i==1));
    else
        % A fully cached default costs no steps. Even when the remaining
        % budget is shorter than that default, A can still use that balance.
        for balance=[4 100 101]
            local=c;local.stepLimit37=x(end-1)+balance;
            [u,m,d]=control37(x,memory,local);
            assert(u(end-6)==balance && d(7)==0 && d(6)==balance && d(17)==0);
            assert(d(11)==(balance==101) && d(14)==(balance==101) && d(25)==0);
            assert(m(4)==balance && m(end-1)==4);
        end
        small=memory;small(3)=reference(18)-x(1)-1;
        [u,m,d]=control37(x,small,c);
        assert(d(17)==1 && u(end-6)==0 && m(4)==0);
    end
end
% Frozen exact C++ comparisons from the same window, layout and outage.
methods={'Main37','NoRush37','NoEnergy37','FixedCap37'};
expected=[207 231 2656135 2562288 150 168 174 434 4;...
          199 219 2640479 2556384 152 177 188 392 4;...
          199 215 2699678 2560848 148 173 175 398 4];
for j=1:numel(methods)
    q=case37(128,972222,3,true,methods{j});v=q.stats;
    if j<=3
        assert(isequal([v.finish v.clear v.vehicleJ v.facilityJ v.ordinary v.p99 v.maximum v.steps v.branches],expected(j,:)));
        target=[78.814814814815 77.222222222222 78.074074074074];
        assert(abs(v.rush-target(j))<1e-10);
    end
    if j==1,main=q;end
    if j==4
        % Both have identical trajectories up to the extra proposal.
        third=find(main.diagnostics(2,:)==3,1);assert(~isempty(third));
        assert(isequal(main.X(:,1:third),q.X(:,1:third)));
        assert(isequal(main.U(:,1:third-1),q.U(:,1:third-1)));
        assert(isequal(main.diagnostics(6:10,third),q.diagnostics(6:10,third)));
        assert(v.branches==main.stats.branches && v.steps==main.stats.steps);
    end
end
checks=struct('baselineCompatible',true,'staleRejected',true,'capChecked',true,'ablations',true);
fprintf('PASS 37 | threshold edges | exact ledger | stale state | partial review rejected | two ablations\n');
end

function guardTests
B=struct('rate',1,'wh',1,'rush',1,'ordinary',1,'p99',1,'maximum',1,'utility',1,'finish',200);
A=B;A.wh=.95;A.utility=2;
% Eight steps advanced with no change to the last exit yield one tick.
u=[0 0 0 1];
[ok,d]=gate37(A,B,[-8 1 0 0],u,3,true);
assert(ok && d(7)==1 && d(8)==8 && d(9)==1);
assert(~gate37(A,B,[-7 1 0 0],u,3,true));
assert(~gate37(A,B,[-8 0 0 1],u,3,true));
assert(gate37(A,B,[-8 5 0 0],u,3,false));
assert(~gate37(A,B,[-8 5 0 0],u,3,true));
A.finish=193;A.rate=1.1;
[ok,d]=gate37(A,B,[-12 12 0 0],u,3,true);
assert(ok && d(7)==12);
assert(~gate37(A,B,[-18 13 0 0],u,3,true));
assert(~gate37(A,B,[-10 6 5 0],u,3,true));
assert(gate37(A,B,[-10 6 5 0],u,2,true));
A.p99=2;
assert(~gate37(A,B,[-100 0 0 0],u,3,true));
A=B;
assert(~gate37(A,B,[0 0 0 0],u,3,true));
end
