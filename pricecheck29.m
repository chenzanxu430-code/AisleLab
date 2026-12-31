function file=pricecheck29(file)
%PRICECHECK29 Export Direct29 decision snapshots for tools/pricecheck29.py.
%   file=pricecheck29() writes to a fresh temporary file. The Python check
%   reads the official policy, layout and demonstration demand separately.
if nargin<1,file=[tempname '.json'];end
assert(~isfile(file),'Choose an unused snapshot filename.');
root=fileparts(mfilename('fullpath'));
addpath(fullfile(root,'native'));
seed=612005;layout=1;
doc=struct('seed',seed,'layout',layout,'method','Direct29');
for n=[32 128]
    c=config261(n,seed,'Direct29',true,[],layout);
    r=result261(c);
    audit=audit261(r.K,r.X,c,r.U);
    assert(audit.jobs==192 && r.stats.reviews==0 && r.stats.steps==0);
    epochs=find(any(r.U(3:2+n,:)>0,1));
    frames=cell(numel(epochs),1);
    for i=1:numel(epochs)
        j=epochs(i); x=r.X(:,j);
        [u,d]=control261(x,c);
        assert(isequal(u,r.U(:,j)) && d.tick==j-1,'Snapshot changed the action.');
        motion=reshape(x(7:6+10*n),n,10);
        orders=reshape(u(3:2+4*n),n,4);
        actors=find(orders(:,1)>0);
        frames{i}=struct('tick',x(1),'priorCapacity',x(2),'nextChange',x(3),...
            'robots',motion(:,1:9),'capacity',u(1),'cooldown',u(2),...
            'inputs',d.inputs,'prices',d.prices,'pool',d.pool,'agents',d.agents,...
            'A',d.A,'B',d.B,'usedB',d.usedB,'actions',[actors orders(actors,:)]); 
    end
    doc.(['fleet' num2str(n)])=struct('theta',c.net29,'frames',{frames});
end
fid=fopen(file,'wt'); assert(fid>=0,'Cannot write snapshots.');
guard=onCleanup(@()fclose(fid)); %#ok<NASGU>
fprintf(fid,'%s\n',jsonencode(doc));
fprintf('Exported Direct29 dispatches to %s\n',file);
end
