function check_transition35()
%CHECK_TRANSITION35 Re-run the two V35 auditors on one native trace.
here = fileparts(mfilename('fullpath'));
root = fileparts(here);
native = fullfile(root, 'native');
legacy = tempname();
mkdir(legacy);
cleaner = onCleanup(@() cleanupCopy(legacy)); %#ok<NASGU>
oldsrc = fullfile(root,'evidence','audit-before.txt');
oldfile = fullfile(legacy,'audit261.m');
newfile = fullfile(native,'audit261.m');
if ~isfile(oldfile)
    data = readbytes(oldsrc);
    fp = fopen(oldfile,'wb');
    assert(fp>0);
    n = fwrite(fp,data,'uint8');
    fclose(fp);
    assert(n==numel(data));
end
old = readbytes(oldfile);
new = readbytes(newfile);
assert(isequal(old,readbytes(oldsrc)));
assert(numel(strfind(new,',''Fixed35'''))==2);
assert(strcmp(strrep(strrep(new,',''Fixed35''',''),char(13),''),strrep(old,char(13),'')));
prev = path;
restore = onCleanup(@() path(prev));
addpath(root,native);
% Same initialization as case35. Generate once, before invoking either auditor.
c = config261(128,974230,'Fixed35',outage34(974230),[],8);
c.mode = 'Fixed35';
c.pulse = true;
c.release(c.release>=8 & c.release<52) = 52;
r = result261(c);
idx = find(r.U(end-5,:)==2);
costs = r.U(end-6,idx);
assert(numel(idx)==2 && all(costs>0) && sum(costs)==536 && r.stats.overrides==1);
assert(size(r.K,1)==252 && r.stats.finish==202 && ~c.disturb);
fprintf('Host %s. One native Fixed35 trace, window 974230, 128 robots, layout 8, burst, no outage.\n',version);
fprintf('The two source files differ only by Fixed35 membership in two policy lists at lines 74 and 86.\n');
fprintf('The trace contains %d samples. Reviews at ticks %d and %d used %d and %d extra steps, %d total.\n', ...
    size(r.K,1),r.X(1,idx),costs,sum(costs));

addpath(legacy,'-begin');
clear audit261
assert(isequal(readbytes(which('audit261')),old));
original = rejected(r,'unexpected branch cost');
assert(original == 96);
fprintf('Original auditor rejected the trace at line %d with "unexpected branch cost".\n',original);
fprintf('It classified Fixed35 outside the review group and required zero branch cost at every tick.\n');
rmpath(legacy);
clear audit261
assert(isequal(readbytes(which('audit261')),new));
a = audit261(r.K,r.X,r.c,r.U);
assert(a.jobs==192 && a.reviews==2 && a.finish==202 && abs(a.whPerOrder-r.stats.wh)<1e-9);
fprintf('Updated auditor accepted the identical trace with %d deliveries, %d reviews and %d override.\n',...
    a.jobs,a.reviews,r.stats.overrides);

% Keep the cumulative ledger consistent in both negative controls.
j = idx(find(r.U(end-2,idx)==1,1));
assert(~isempty(j));
bad = r;
bad.U(end-6,j) = 0;
bad.X(end-1,j+1:end) = bad.X(end-1,j+1:end) - r.U(end-6,j);
rejected(bad,'missing replay cost');
bad.U(end-5,j) = 1;
bad.X(end-2,j+1:end) = bad.X(end-2,j+1:end)-1;
rejected(bad,'review timing');
fprintf('Negative controls passed. A zero-cost review triggered "missing replay cost". A hidden required review triggered "review timing".\n');
fprintf('PASS. The change concerns trace validation. The scheduler, inputs and trajectory stayed fixed.\n');
end

function line = rejected(r,reason)
line = 0;
try
    audit261(r.K,r.X,r.c,r.U);
catch e
    if ~strcmp(e.identifier,'Aisle261:Audit') || ~strcmp(e.message,['Trace validation failed: ' reason '.'])
        rethrow(e);
    end
    ii = find(strcmp({e.stack.name},'audit261'),1);
    assert(~isempty(ii));
    line = e.stack(ii).line;
end
assert(line>0,['Expected rejection for ' reason]);
end

function s = readbytes(file)
f = fopen(file,'rb');
assert(f>0);
s = char(fread(f,Inf,'uint8=>uint8')');
fclose(f);
end


function cleanupCopy(folder)
file=fullfile(folder,'audit261.m');
if isfile(file), delete(file); end
rmdir(folder);
end

