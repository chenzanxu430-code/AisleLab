function result=test40
%TEST40 Local decision regression. No Simulink installation is required.
base=case40(128,974125,8,false,'Main39');
old=case39(128,974125,8,false,'Main39');
assert(isequal(old.X,base.X) && isequal(old.U,base.U) && isequal(old.K,base.K));
assert(base.c.pick(111)==base.c.pick(136));
for job=[111 136]
    [z,~,g]=probe40(base,job);
    assert(z(end,1)==128);
    assert(isequal(z(ismember(z(:,1),[120 126 128]),14),[10;11;30]));
    assert(isequal(g(ismember(g(:,1),[120 126 128]),5),[9676;1384;0]));
end
assert(isequal(base.X(1286+[111 136],end),[219;222]));
for key=[974125 8 0 111 136;974189 5 0 93 171;972128 8 1 157 0]'
    r=case40(128,key(1),key(2),key(3),'Main40');
    c=r.c;
    ticks=[1 43 73 113];
    for job=key(4:5)'
        if ~job,continue;end
        [z,~,g]=probe40(r,job);
        assert(all(z(:,7)<=16) && all(z(:,8)<=z(:,10)) && ...
            all(z(:,11)<=z(:,10)) && z(end,12)==1);
        assert(isequal(g(:,1),z(z(:,10)>0,1)) && all(g(:,5)>=0) && g(end,5)==0);
        ticks(end+1)=z(end,1)+1; %#ok<AGROW>
    end
    assert(r.stats.steps==0 && r.stats.branches==0 && r.stats.reviews==0);
    for k=unique(ticks)
        x=observe261(r.X(:,k),c);
        [u,m,d]=control40(x,r.memory(:,k),c);
        assert(isequal(u,r.U(:,k)) && isequal(m,r.memory(:,k+1)) && isequal(d,r.diagnostics(:,k)));
        assert(isequal(plant38(x,u,c),r.X(:,k+1)));
    end
    if key(1)~=974125,continue;end
    % At the first dispatch only visible ordinary jobs may affect the
    % per-location census. Neither group position nor the price change consumes a slot.
    x=observe261(r.X(:,1),c);
    [~,detail]=proposal40(x,c);
    ids=detail.orderIds;
    free=find(x(7:6+c.n)==0);
    for i=1:numel(ids)
        j=ids(i);
        if c.rush(j),continue;end
        count=nnz(c.pick(ids)==c.pick(j) & ~c.rush(ids));
        peers=ids(c.pick(ids)==c.pick(j) & ~c.rush(ids));
        room=max(0,18-min(c.fromHome(j,free)));
        assert(isequal(detail.signals(i,[1 2 3 6]),[count c.J j==min(peers) room]));
    end
    % Check both sides of the group threshold on exactly the same live state.
    off=c;off.rule40.To=c.J;
    [~,yes]=proposal40(x,off);
    assert(isequal(yes.signals(ids==111,4),c.rule40.Group+c.rule40.Same));
    assert(isequal(yes.signals(ids==136,4),c.rule40.Group));
    off.rule40.To=c.J-1;
    [~,no]=proposal40(x,off);
    assert(all(no.signals(:,4)==0));
    % The two pricing ablations remove their own terms only.
    off=c;off.rule40.group=false;
    [~,q]=proposal40(x,off);
    assert(all(q.signals(:,4)==0) && isequal(q.signals(:,5),detail.signals(:,5)));
    off=c;off.rule40.slack=false;
    [~,q]=proposal40(x,off);
    assert(all(q.signals(:,5)==0) && isequal(q.signals(:,4),detail.signals(:,4)));
    % Restoring all three choices reproduces the old controller at the
    % same input, including its exact vehicle and station identifiers.
    off.rule40.group=false;off.rule39=base.c.rule39;
    for k=[1 57 91 121]
        x=observe261(base.X(:,k),off);
        assert(isequal(proposal40(x,off),proposal39(x,base.c)));
    end
end
result=struct('oldOrderTimes',true,'groups',true,'repeatable',true,'noRollouts',true);
fprintf('PASS 40 | location counts | matched costs | repeated controls | direct dispatch\n');
end
