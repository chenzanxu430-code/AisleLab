function result=test39
%TEST39 Replay the loss, the joint price and the station controls.
a=case39(128,974189,5,false,'Main38');
[z,~,g]=probe39(a,93);
assert(isequal(sum(z(:,[6 8 10 11 12]),1),[61 2 24 2 1]));
assert(z(end,1)==130 && z(end,13)==24 && all(z(z(:,1)>=16 & z(:,1)<60,10)==0));
assert(isequal(g(g(:,1)==14,:),[14 93 192034 192034 0]));
assert(isequal(g(g(:,1)==124,:),[124 93 54382 55518 1136]));
assert(isequal(g(g(:,5)==0,1),[14;114;130]));
% Reusing the V38 entry also checks the factored Simulink controller.
old=case38(128,974189,5,false,'Main38');
assert(isequal(a.X,old.X) && isequal(a.U,old.U) && isequal(a.K,old.K));
for row=[974189 0 93;974517 1 13]'
    r=case39(128,row(1),5,row(2),'Main39');
    [z,~,g]=probe39(r,row(3));
    assert(all(z(:,7)<=16) && all(z(:,8)<=z(:,10)) && ...
        all(z(:,11)<=z(:,10)) && z(end,12)==1);
    assert(isequal(g(:,1),z(z(:,10)>0,1)) && all(g(:,5)>=0) && g(end,5)==0);
    assert(r.stats.steps==0 && r.stats.branches==0 && r.stats.reviews==0);
    if row(1)==974517
        assert(z(end,1)==2 && r.X(6+10*r.c.n+13,end)==60);
    else
        assert(z(end,1)==16 && r.X(6+10*r.c.n+93,end)==71);
    end
    for k=unique([1 43 73 113 z(end,1)+1])
        x=observe261(r.X(:,k),r.c);
        [u,m,d]=control39(x,r.memory(:,k),r.c);
        assert(isequal(u,r.U(:,k)) && isequal(m,r.memory(:,k+1)) && isequal(d,r.diagnostics(:,k)));
        assert(isequal(plant38(x,u,r.c),r.X(:,k+1)));
    end
end
% Fixed dispatch target removes the adaptive term without changing K or J.
s=case39(128,974189,5,false,'Fixed39');
z=probe39(s,93);assert(all(z(z(:,6)>0,18)==s.c.rule39.T));
result=struct('tie',true,'actualDecisions',true,'repeatable',true,'recovery',true);
fprintf('PASS 39 | candidate rankings | constrained matching | controls | zero rollouts\n');
end
