function [trace,Z,gaps]=trace39(r,job,folder)
%TRACE39 Write native history and reconstruct one decision trail.
%   addpath('v39/matlab')
%   trace39(case39(128,974189,5,false,'Main38'),93,'myEvidence')
here=fileparts(mfilename('fullpath'));
addpath(fullfile(fileparts(fileparts(here)),'demo'));
if ~isfolder(folder),mkdir(folder);end
c=r.c;prefix=fullfile(folder,sprintf('%d_%s_P%d',c.seed,c.mode,c.pulse));
history=[prefix '.json'];audit=[prefix '_order' num2str(job) '.csv'];
gapFile=[prefix '_gap' num2str(job) '.csv'];
assert(~isfile(history) && ~isfile(audit) && ~isfile(gapFile),'Choose an unused output folder.');
[Z,~,gaps]=probe39(r,job,audit);
trace=trace35(r,history);
assert(trace.jobs(job).tick==Z(end,1) && trace.jobs(job).robot==Z(end,13));
if ~isempty(gaps)
    h=fopen(gapFile,'wt');assert(h>=0);guard=onCleanup(@()fclose(h)); %#ok<NASGU>
    fprintf(h,'tick,order,decidedCost,forcedCost,gap\n');
    fprintf(h,'%d,%d,%d,%d,%d\n',gaps.');
end
end
