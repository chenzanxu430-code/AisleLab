function checks=test38
%TEST38 Exercise the direct policy, service locks and both archived controls.
r=case38(128,974517,5,true,'Main38');n=r.c.n;
assert(all(r.diagnostics(3,:)==0) && r.stats.steps==0 && r.stats.branches==0);
assert(all(r.diagnostics(25,:)==800) && r.stats.changedPack>0);
flags=3+4*n:2+5*n;
assert(isequal(sum(r.U(flags,:),1),r.diagnostics(29,:)+r.diagnostics(30,:)));
assert(all(sum(r.diagnostics(29:30,:),2)==192));
% Repeated Simulink evaluations use exactly the same inputs.
for k=unique([1 73 113 find(r.diagnostics(34,:)>0,1)])
    obs=observe261(r.X(:,k),r.c);
    [u,m,d]=control38(obs,r.memory(:,k),r.c);
    assert(isequal(u,r.U(:,k)) && isequal(m,r.memory(:,k+1)) && isequal(d,r.diagnostics(:,k)));
    assert(isequal(plant38(obs,u,r.c),r.X(:,k+1)));
end
% No grant at an available station with work, and no double grant.
k=find(r.diagnostics(30,:)>0,1);bad=r.U(:,k);
bad(flags)=0;refuse(r.X(:,k),bad,r.c,'Available station left idle.');
bad=r.U(:,1);bad(flags(1))=1;refuse(r.X(:,1),bad,r.c,'Grant requires a waiting robot.');
bad(flags(1))=2;refuse(r.X(:,1),bad,r.c,'Invalid grant command.');
lockTests(r.c);
% A legacy ID-based grant must have no effect on any archived transition.
for method={'Carry36','Main37'}
    a=case38(n,974517,5,true,method{1});
    b=case37(n,974517,5,true,method{1});
    assert(isequal(a.X,b.X) && isequal(a.U([1:2+4*n end-6:end],:),b.U) && isequal(a.K,b.K));
    assert(isequal(a.memory([1:6 7+n:end],:),b.memory));
    assert(isequal(a.diagnostics(1:26,:),b.diagnostics));
    assert(a.stats.changedQC==0 && a.stats.changedPack==0);
end
checks=struct('direct',true,'oldTransitions',true,'outage',true,'locks',true,'repeatable',true);
fprintf('PASS 38 | direct actions | station grants | outage and ties | exact legacy transitions\n');
end

function lockTests(c)
% Two robots at the same packer, with a smaller ID on the urgent order.
n=c.n;c.disturb=true;c.rush(1:2)=[1;0];c.release(1:2)=20;
c.T38=11;c.R38=300;c.Y38=1;
x=c.x0;x(1)=100;R=reshape(x(7:6+10*n),n,10);
R(1:2,1:5)=[7 0 1 2 4;7 0 2 3 4];
x(7:6+10*n)=R(:);x(7+10*n:8+10*n)=-1;
wait=zeros(n,1);wait(2)=5;
[grant,next]=grant38(x,wait,c);
assert(~any(grant) && next(1)==1 && next(2)==6);
u=zeros(c.nu38,1);u(1)=8;bits=3+4*n:2+5*n;
u(bits(1))=1;refuse(x,u,c,'Occupied or unavailable station.');
x(1)=112;
% At age 92 the wait threshold is 6 ticks. Below it, urgency wins.
grant=grant38(x,wait,c);assert(grant(1)==1 && grant(2)==0);
[grant,clocks]=grant38(x,next,c);assert(grant(2)==1 && clocks(2)==0 && clocks(1)==2);
u(bits(2))=1;refuse(x,u,c,'Conflicting grants.');
u(bits)=grant;y=plant38(x,u,c);
P=reshape(y(7:6+10*n),n,10);
assert(P(2,1)==8 && P(2,2)==10 && P(1,1)==7);
assert(~any(grant38(y,clocks,c)));
u(bits(2))=0;u(bits(1))=1;refuse(y,u,c,'Occupied or unavailable station.');
c.rush(1)=0;
grant=grant38(x,zeros(n,1),c);assert(grant(1)==1 && grant(2)==0);
end

function refuse(x,u,c,expected)
try
    plant38(x,u,c);
catch problem
    assert(containsText(problem.message,expected));return
end
error('Aisle38:Accepted','Invalid station command was accepted.');
end

function yes=containsText(message,fragment)
yes=~isempty(strfind(message,fragment)); %#ok<STREMP>
end
