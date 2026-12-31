function summary=export37(r,folder,stem,host)
%EXPORT37 Write independent JSON summary, per-tick KPIs and order census.
% For a native run use export37(r,newFolder). Existing files are protected.
if nargin<3
    stem=sprintf('Aisle37_%s_L%d_N%d_S%d_P%d',r.c.mode,r.c.layout,r.c.n,r.c.seed,r.c.pulse);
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
Z=zeros(r.c.J,8);Z(:,1:3)=[(1:r.c.J)' r.c.release r.c.rush];
for k=1:size(r.U,2)
    a=reshape(r.U(3:2+4*r.c.n,k),r.c.n,4);
    ids=find(a(:,1)>0); jobs=a(ids,1);
    if ~isempty(ids)
        assert(all(Z(jobs,5)==0));
        Z(jobs,4:7)=[repmat(k-1,numel(ids),1) ids a(ids,2:3)];
    end
end
assert(all(Z(:,5)>0)); Z(:,8)=delivered;
writeCSV(files{2},'tick,pending,shipped,capacity,active,qc,packing,minSocPct,totalWh,waitTicks,lastExit',r.K);
writeCSV(files{3},'order,release,urgent,dispatch,robot,qc,pack,delivered',Z);
writeCSV(files{4},strjoin(r.c.fields37,','),r.diagnostics.');
s=fopen(files{1},'wt');assert(s>=0);guard=onCleanup(@()fclose(s)); %#ok<NASGU>
fprintf(s,'%s\n',jsonencode(summary));
end

function writeCSV(file,header,x)
s=fopen(file,'wt');assert(s>=0);guard=onCleanup(@()fclose(s)); %#ok<NASGU>
fprintf(s,'%s\n',header);
fprintf(s,[repmat('%.17g,',1,size(x,2)-1) '%.17g\n'],x.');
end
