function [trace,trails,costs]=trace40(r,ids,folder)
%TRACE40 Save one native trajectory and replay each focal order.
%   addpath('v40/matlab')
%   trace40(case40(128,974125,8,false,'Main39'),[111 136],'myEvidence')
here=fileparts(mfilename('fullpath'));
addpath(fullfile(fileparts(fileparts(here)),'demo'));
if ~isfolder(folder),mkdir(folder);end
c=r.c;prefix=fullfile(folder,sprintf('%d_%s_P%d',c.seed,c.mode,c.pulse));
history=[prefix '.json'];
assert(~isfile(history),'Choose an unused output folder.');
assert(~isempty(ids) && numel(unique(ids))==numel(ids) && all(ismember(ids,1:c.J)));
trails=cell(1,numel(ids));costs=trails;
for k=1:numel(ids)
    job=ids(k);audit=[prefix '_order' num2str(job) '.csv'];
    gapFile=[prefix '_gap' num2str(job) '.csv'];
    assert(~isfile(audit) && ~isfile(gapFile),'Choose an unused output folder.');
    [trails{k},~,costs{k}]=probe40(r,job,audit);
    if ~isempty(costs{k}),writeCosts(gapFile,costs{k});end
end
trace=trace35(r,history);
for k=1:numel(ids)
    q=trace.jobs(ids(k));Z=trails{k};
    assert(q.tick==Z(end,1) && q.robot==Z(end,13));
end
end

function writeCosts(file,x)
h=fopen(file,'wt');assert(h>=0);guard=onCleanup(@()fclose(h)); %#ok<NASGU>
fprintf(h,'tick,order,decidedCost,forcedCost,gap\n');
fprintf(h,'%d,%d,%d,%d,%d\n',x.');
end
