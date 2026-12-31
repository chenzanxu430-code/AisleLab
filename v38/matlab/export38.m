function summary=export38(r,folder,stem,host)
%EXPORT38 Write independent JSON summary, per-tick KPIs and order census.
% For a native run use export38(r,newFolder). Existing files are protected.
if nargin<3
    stem=sprintf('Aisle38_%s_L%d_N%d_S%d_P%d',r.c.mode,r.c.layout,r.c.n,r.c.seed,r.c.pulse);
end
if nargin<4,host=struct('engine','Native','version',version);end
if ~isfolder(folder),mkdir(folder);end
prefix=fullfile(folder,stem);
files={[prefix '.json'],[prefix '_kpis.csv'],[prefix '_orders.csv'],[prefix '_diagnostics.csv']};
for i=1:numel(files),assert(~isfile(files{i}),'Output already exists. Choose a new directory.');end
summary=struct('seed',r.c.seed,'policy',r.c.mode,'layout',r.c.layout,'pulse',r.c.pulse,...
    'robots',r.c.n,'orders',r.c.J,'outages',r.c.disturb,'tickSeconds',2,'stats',r.stats,...
    'events',{r.events},'host',host);
delivered=r.X(7+10*r.c.n:end-3,end);
Z=zeros(r.c.J,17);Z(:,1:3)=[(1:r.c.J)' r.c.release r.c.rush];
for k=1:size(r.U,2)
    a=reshape(r.U(3:2+4*r.c.n,k),r.c.n,4);
    ids=find(a(:,1)>0); jobs=a(ids,1);
    if ~isempty(ids)
        assert(all(Z(jobs,5)==0));
        Z(jobs,4:7)=[repmat(k-1,numel(ids),1) ids a(ids,2:3)];
    end
end
assert(all(Z(:,5)>0)); Z(:,8)=delivered;
% Recover stage timestamps from the actual post-reopen state sequence.
% Entry to phase 5 or 8 is visible one sample after service starts.
for j=1:r.c.J
    t=Z(j,4);robot=Z(j,5);
    phases=r.X(6+robot,t+2:end);
    v=t+[find(phases==2,1) find(phases==4,1) find(phases==5,1)-1 ...
        find(phases==7,1) find(phases==8,1)-1 find(phases==9,1) ...
        find(phases==0 | phases==10,1)];
    assert(numel(v)==7 && all(diff(v)>=0) && v(6)+8==delivered(j));
    Z(j,9:17)=[v v(3)-v(2) v(5)-v(4)];
end
writeCSV(files{2},'tick,pending,shipped,capacity,active,qc,packing,minSocPct,totalWh,waitTicks,lastExit',r.K);
writeCSV(files{3},['order,release,urgent,dispatch,robot,qc,pack,delivered,' ...
    'arrivePick,arriveQC,startQC,arrivePack,startPack,startBelt,returned,waitQC,waitPack'],Z);
writeCSV(files{4},strjoin(r.c.fields38,','),r.diagnostics.');
s=fopen(files{1},'wt');assert(s>=0);guard=onCleanup(@()fclose(s)); %#ok<NASGU>
fprintf(s,'%s\n',jsonencode(summary));
end

function writeCSV(file,header,x)
s=fopen(file,'wt');assert(s>=0);guard=onCleanup(@()fclose(s)); %#ok<NASGU>
fprintf(s,'%s\n',header);
fprintf(s,[repmat('%.17g,',1,size(x,2)-1) '%.17g\n'],x.');
end
