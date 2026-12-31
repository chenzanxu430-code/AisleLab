function report = check_native35(seed)
%CHECK_NATIVE35 Compare all ten native MATLAB policies against released C++ results.
% addpath('benchmark')
% report = check_native35;           % 10 policies on window 974958
% report = check_native35('all');    % all 30 selected episodes
% report = check_native35(972001);   % 32 robots, layout 1, natural arrivals
if nargin == 0, seed = 974958; end
here = fileparts(mfilename('fullpath'));
old = path;
restore = onCleanup(@() path(old)); %#ok<NASGU>
addpath(fileparts(here));
file = fopen(fullfile(here,'anchors.csv'),'rt');
assert(file >= 0,'Cannot open anchors.csv');
closeFile = onCleanup(@() fclose(file)); %#ok<NASGU>
assert(strcmp(fgetl(file),['seed,fleet,layout,pulse,method,finish,vehicleJ,facilityJ,' ...
    'rush,p95,p99,maximum,reviews,steps,overrides,eligible,work']),'Unexpected header');
refs = textscan(file,['%f%f%f%f%s' repmat('%f',1,12)],'Delimiter',',');
assert(numel(refs{1}) == 30,'Expected three sets of ten policies');
if isequal(seed,'all')
    indices = 1:30;
else
    assert(isnumeric(seed) && isscalar(seed) && ismember(seed,[972001 974230 974958]), ...
        'Select 972001, 974230, 974958 or ''all''.');
    indices = find(refs{1} == seed)';
    assert(numel(indices) == 10,'Incomplete policy set');
end
report = struct('seed',{},'method',{},'maxError',{});
for i = indices
    id = refs{1}(i); n = refs{2}(i); layout = refs{3}(i);
    pulse = refs{4}(i); method = refs{5}{i};
    r = case35(n,id,layout,pulse,method);
    s = r.stats;
    observed = [s.finish r.X(4,end) r.X(end,end) s.rush s.ordinary s.p99 s.maximum ...
        s.reviews s.steps s.overrides s.eligible s.work];
    expected = cellfun(@(x) x(i),refs(6:end));
    err = max(abs(observed - expected));
    assert(err < 1e-9,'Reference mismatch for %d %s',id,method);
    report(end+1) = struct('seed',id,'method',method,'maxError',err); %#ok<AGROW>
    fprintf('%d  %-9s  %8.3f exits/100 ticks  %8.5f Wh/task  %4d s P99\n', ...
        id,method,s.rate,s.wh,2*s.p99);
end
fprintf('PASS. %d native episodes matched 12 archived fields each.\n',numel(report));
end
