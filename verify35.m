function proof=verify35(file)
%VERIFY35 Verify dispatch, causal input use, physics, and simulated callbacks.
% No Simulink compiler or GUI is needed. Use demo35('host') for that test.
if nargin<1,file='';end
assert(isempty(file)||~isfile(file));
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'native'),fullfile(root,'tests'));
proof=struct('engine','MATLAB','version',version,'simulinkExecuted',false,'episodes',0,...
    'tables',0,'matchedPriceCells',0,'auditedBatches',0,'returnQuotes',0,'editedFutures',0,...
    'editedSamples',0,'replayedArms',0,'mockSamples',0,'rejectedMutations',0,'layoutChecks',0);
if exist('OCTAVE_VERSION','builtin'),proof.engine='GNU Octave';end
proof.activeLevels=[];
for n=[32 128]
    c=config261(n,972001,'Neural35',1,[],4);
    ref=config261(n,972001,'Adaptive31',1,[],4);
    alt=config261(n,972001,'Priority31',1,[],4);
    full=config261(n,972001,'Fusion32',1,[],4);
    assert(isequal(c.head33(1).table,ref.table31) && isequal(c.head33(9).table,full.table31));
    for level=0:8
        h=c.head33(level+1);
        q=sign(full.fusion).*floor((abs(full.fusion)*level+4)/8);
        assert(isequal(h.fusion,q));
        g=q(1+mod((0:1457)',2));g=g(:);
        diff=alt.table31-ref.table31;
        want=ref.table31+sign(diff).*floor((abs(diff).*g+500)/1000);
        assert(isequal(h.table,want));
        proof.tables=proof.tables+1;proof.matchedPriceCells=proof.matchedPriceCells+numel(want);
    end
    v=c;v.mode='Hard35';[level,q]=select35(v,1,4,192,c.release(1));
    assert(level==8*(n==128) && ~any(q));
    v.mode='Static35';[~,q1]=select35(v,1,4,192,c.release(1));
    [~,q2,x2]=select35(v,1:40,8,40,142);assert(isequal(q1,q2) && ~any(x2(4:8)));
    v.mode='Bias35';[~,q1,x1]=select35(v,1,4,192,c.release(1));
    [~,q2,x2]=select35(v,1:40,8,40,142);assert(isequal(q1,q2) && ~any([x1 x2]));
    v.mode='NoPrice35';[~,q]=select35(v,1,4,192,c.release(1));assert(~any(q));
    v.mode='Neural35';[~,a1]=select35(v,1,4,192,c.release(1));
    [~,a2]=select35(v,1:40,8,40,142);assert(any(a1~=a2));
    for map=[1 4 8]
        seed=972001+(map==1);if map==8,seed=974958;end;base=config261(n,seed,'Neural35',outage34(seed),[],map);
        if map~=1,base.release(base.release>=8 & base.release<52)=52;end
        if map==8,assert(base.W==58 && base.H==34 && numel(unique(base.pick))>10);end
        proof.layoutChecks=proof.layoutChecks+1;
        r=result261(base);test=base;test.mode='Fixed35';f=result261(test);
        for each={r,f}
            y=each{1};v=audit261(y.K,y.X,y.c,y.U);h=y.stats;
            assert(h.finish==v.finish && abs(h.wh-v.whPerOrder)<1e-9 && v.jobs==192);
            assert(h.steps<=3600*h.reviews && h.reviews<=2);
            lag=y.X(7+10*n:end-3,end)-base.release;
            plain=sort(lag(~base.rush));
            assert(plain(ceil(99*numel(plain)/100))==h.p99 && plain(end)==h.maximum);
            proof.episodes=proof.episodes+1;
        end
        assert(f.stats.reviews==min(2,f.stats.eligible) && r.stats.reviews==0);
        assert(f.stats.rate>=r.stats.rate && f.stats.wh<=r.stats.wh && ...
            f.stats.rush<=r.stats.rush && f.stats.ordinary<=r.stats.ordinary && f.stats.p99<=r.stats.p99 && f.stats.maximum<=r.stats.maximum);
        for k=find(f.U(end-5,:)==2)
            d=review31(f,k-1);assert(d.trial.steps==f.U(end-6,k));
            proof.replayedArms=proof.replayedArms+2;
        end
        for k=find(any(r.U(3:2+n,:)>0,1))
            [u,d]=control261(r.X(:,k),base);
            assert(isequal(u,r.U(:,k)) && numel(d.agents)<=4 && numel(d.pool)<=16);
            assert(all(base.release(d.pool)<k) && numel(unique(d.pool))==numel(d.pool));
            assert(numel(d.residual34)==16 && all(d.residual34==round(d.residual34)));
            assert(d.level33>=0 && d.level33<=8 && d.level33==fix(d.level33));
            proof.activeLevels=unique([proof.activeLevels d.level33]);
            assert(all(d.excess>=0) && all(d.excess==fix(d.excess)));
            proof.returnQuotes=proof.returnQuotes+nnz(d.excess);
            proof.auditedBatches=proof.auditedBatches+1;
        end
        % Perturb the entire hidden suffix of releases and geometry. The
        % cumulative number of tasks is known, but no future order is visible.
        h=base;ix=find(h.release>=52);
        if ~isempty(ix)
            h.release(ix)=h.release(ix)+47;h.rush(ix)=1-h.rush(ix);h.kg(ix)=25;
            for key={'fromHome','toQC','pick','radius32'}
                h.(key{1})(ix,:)=h.(key{1})(flipud(ix),:);
            end
            for j=1:3
                h.ret33{j}(ix,:)=h.ret33{j}(flipud(ix),:);
                h.complete33{j}(ix)=h.complete33{j}(flipud(ix));
            end
            for k=1:52
                [modified,dm]=control261(r.X(:,k),h);
                [original,doBase]=control261(r.X(:,k),base);
                assert(isequal(modified,r.U(:,k)) && isequal(original,modified));
                if isstruct(dm) && isfield(dm,'residual34')
                    assert(isequal(dm.residual34,doBase.residual34) && isequal(dm.priceTable,doBase.priceTable));
                end
            end
            proof.editedFutures=proof.editedFutures+1;proof.editedSamples=proof.editedSamples+52;
        end
        if n==32 && map==4
            faults=audit_test261(r.K,r.X,r.c,r.U);
            proof.rejectedMutations=proof.rejectedMutations+faults.count;
        end
    end
    if n==32,kind='Neural35';else,kind='Fixed35';end
    host=block_test261(n,972001,kind,true,[],8);
    proof.mockSamples=proof.mockSamples+host.samples;
    proof.rejectedMutations=proof.rejectedMutations+6;
end
assert(proof.matchedPriceCells==18*14580 && proof.episodes==12 && proof.returnQuotes>0);
assert(proof.replayedArms>0 && proof.editedFutures>=4 && proof.mockSamples>0);
assert(numel(proof.activeLevels)>=3);disp(proof);
if ~isempty(file)
    f=fopen(file,'wt');assert(f>=0);guard=onCleanup(@()fclose(f)); %#ok<NASGU>
    fprintf(f,'%s\n',jsonencode(proof));
end
end
