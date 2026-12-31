function out=trace35(r,file)
% TRACE35 Reconstruct a V35 case from native samples. No interpolation.
%   out = trace35(case35(128,974958,8,true,'Neural35'))
%   trace35(r,'trace.json') writes the same record to a new file.
c=r.c; n=c.n; K=r.K; U=r.U; X=r.X;
assert(isempty(c.bms) && size(X,2)==size(U,2) && size(U,2)==size(K,1));
assert(isequal(K(:,1),(0:size(K,1)-1)'));
out=struct('seed',c.seed,'layout',c.layout,'method',c.mode,'pulse',c.pulse,...
    'outages',c.disturb,'fleet',n,'tickSeconds',2,'W',c.W,'H',c.H);
for field={'walls','home','q','b','pick'}
    key=field{1}; pos=c.(key);
    out.(key)=[c.X(pos) c.Y(pos)];
end
delivered=X(7+10*n:end-3,end); assert(all(delivered>0));
assigned=zeros(c.J,1);
phases=X(7:6+n,:);
% Stage transition timestamps refer to the state seen BEFORE dispatch.
% A robot starts its home-to-pickup leg in the dispatch tick itself.
for k=1:size(K,1)
    tick=k-1;
    a=reshape(U(3:2+4*n,k),n,4);
    for robot=find(a(:,1)>0)'
        j=a(robot,1); q=a(robot,2); b=a(robot,3);
        assert(~assigned(j) && c.release(j)<=tick && phases(robot,k)==0);
        assigned(j)=robot;
        speed=[c.fromHome(j,robot) c.toQC(j,q) c.toPack(q,b) c.back(b,robot)];
        p=phases(robot,k+1:end);
        loaded=tick+find(p==2,1);
        qcArrival=tick+find(p==4,1);
        qcStart=tick+find(p==5,1)-1;
        packArrival=tick+find(p==7,1);
        packStart=tick+find(p==8,1)-1;
        belt=tick+find(p==9,1);
        returned=tick+find(p==0 | p==10,1);
        assert(delivered(j)==belt+8 && returned==belt+speed(4));
        if ~c.disturb
            assert(isequal([loaded-tick qcArrival-loaded-4 packArrival-qcStart-8],speed(1:3)));
            assert(belt==packStart+11 && qcArrival<=qcStart && packArrival<=packStart);
        end
        jobs(j)=struct('job',j,'robot',robot,'qc',q,'pack',b,'tick',tick,...
            'release',c.release(j),'delivered',delivered(j),'urgent',logical(c.rush(j)),...
            'kg',c.kg(j),'arrivePick',loaded,'arriveQC',qcArrival,'startQC',qcStart,...
            'arrivePack',packArrival,'startPack',packStart,'startBelt',belt,...
            'returned',returned,'distance',speed); %#ok<AGROW>
    end
end
assert(all(assigned>0) && K(end,3)==c.J && K(end,5)==0);
out.jobs=jobs;
cols={'tick','pending','shipped','capacity','active','qc','packing',...
    'minSocPct','totalWh','waitTicks','lastExit'};
for k=1:size(K,1)
    for f=1:numel(cols), timeline(k).(cols{f})=K(k,f); end %#ok<AGROW>
    assert(sum(delivered<=k-1)==K(k,3));
    assert(sum([jobs.tick]<k-1 & [jobs.returned]>k-1)==K(k,5));
end
out.ticks=timeline;
out.stats=r.stats;
out.reviewTicks=find(U(end-5,:)==2)-1;
out.overrideTicks=find(U(end-5,:)==2 & U(end-2,:)==0)-1;
if nargin>=2
    assert(~isfile(file),'Please specify an unused file.');
    stream=fopen(file,'wt');assert(stream>=0);guard=onCleanup(@()fclose(stream)); %#ok<NASGU>
    fprintf(stream,'%s\n',jsonencode(out));
end
end
