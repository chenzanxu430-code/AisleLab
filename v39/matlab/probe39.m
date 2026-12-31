function [Z,fields,gaps]=probe39(r,j,file)
%PROBE39 Replay the decisions from release until the real dispatch of job j.
% No change to the simulation. Every recorded decision is checked against U.
c=r.c;n=c.n;
assert(isscalar(j) && j>=1 && j<=c.J && j==floor(j));
k=find(any(r.U(3:2+n,:)==j,1));
assert(numel(k)==1);
fields={'tick','order','age','pending','free','opportunity','poolSize',...
    'seeded','poolPosition','inPool','immediate','selected','robot','bestPickup',...
    'agentPickup','span','fillRank','deadline'};
Z=zeros(k-c.release(j),numel(fields));gaps=zeros(0,5);
for t=c.release(j):k-1
    a=t-c.release(j)+1;
    x=observe261(r.X(:,t+1),c);ph=x(7:6+n);free=find(ph==0);
    J=x(7+10*n:end-3);pending=find(c.release<=t & J==0);assert(any(pending==j));
    opportunity=mod(t,2)==0 && ~isempty(free);
    Z(a,1:6)=[t j a-1 numel(pending) numel(free) opportunity];
    Z(a,end)=-1;
    if ~opportunity,continue;end
    cmd=r.U(:,t+1);
    if strcmp(c.mode,'Carry36')
        base=c;base.mode='Neural35';
        [~,detail]=control261(x,base);
        first=detail.A(:,1);
        assert(isequal(control37(x,[r.memory(1:6,t+1);r.memory(7+n:end,t+1)],c),...
            [cmd(1:2+4*n);cmd(end-6:end)]));
    else
        [raw,detail]=proposal39(x,c);
        first=detail.A;
        if ~c.new38
            raw=control37(x,[r.memory(1:6,t+1);r.memory(7+n:end,t+1)],c);
            detail=rmfield(detail,'cost');
        end
        assert(isequal(raw,[cmd(1:2+4*n);cmd(end-6:end)]),'Dispatch replay differs.');
    end
    assert(isequal(pending,detail.orderIds));
    pool=detail.pool;agents=detail.agents;m=numel(agents);
    assert(numel(pool)==min(16,numel(pending)) && numel(unique(pool))==numel(pool));
    seeded=any(pool(1:m)==j);pos=[find(pool==j,1);0];
    selected=[find(cmd(3:2+n)==j);0];
    best=min(c.fromHome(j,free));near=min(c.fromHome(j,agents));
    span=c.complete33{detail.capacity/8}(j);
    rank=0;
    if ~seeded
        quote=1000*min(c.fromHome(pending,agents),[],2)-45000*c.rush(pending) ...
            -120*(t-c.release(pending))-round(1000*detail.adjustment);
        if isfield(detail,'poolBonus'),quote=quote-detail.poolBonus;end
        quote(ismember(pending,pool(1:m)))=Inf;
        [~,order]=sort(quote);
        rank=find(pending(order)==j);
    end
    Z(a,7:17)=[numel(pool) seeded pos(1) pos(1)>0 any(first==j) ...
        selected(1)>0 selected(1) best near span rank];
    if isfield(detail,'deadline'),Z(a,18)=detail.deadline(pending==j);end
    if nargout>2 && pos(1) && isfield(detail,'cost')
        % Offline audit only. Force j into each current slot and solve the
        % remaining assignment. Costs are model units, not time estimates.
        C=detail.cost;chosen=detail.choice(:);rr=(1:size(C,1))';
        ref=sum(C(sub2ind(size(C),rr,chosen)));bestForced=Inf;
        for i=1:m
            D=C;D(i,:)=[];D(:,pos(1))=[];v=C(i,pos(1));
            if ~isempty(D)
                other=assign31(D);
                v=v+sum(D(sub2ind(size(D),(1:size(D,1))',other(:))));
            end
            bestForced=min(bestForced,v);
        end
        assert(bestForced>=ref && (~selected(1) || bestForced==ref));
        gaps(end+1,:)=[t j ref bestForced bestForced-ref]; %#ok<AGROW>
    end
end
assert(sum(Z(:,12))==1 && Z(end,12)==1 && all(Z(:,11)<=Z(:,10) & Z(:,12)<=Z(:,10)));
if nargin>=3
    assert(~isfile(file),'Choose an unused audit filename.');
    h=fopen(file,'wt');assert(h>=0);guard=onCleanup(@()fclose(h)); %#ok<NASGU>
    fprintf(h,'%s\n',strjoin(fields,','));
    fprintf(h,[repmat('%d,',1,size(Z,2)-1) '%d\n'],Z.');
end
end
