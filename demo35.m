function run=demo35(mode,fleet,seed,layout,pulse)
%DEMO35 Live comparison of zero-review dispatch and the inherited baseline.
% auto displays a figure and attempts Simulink. host requires a verified model.
% batch exports SVG, traces and JSON. native displays without using Simulink.
if nargin<1,mode='auto';end
if nargin<2,fleet=128;end
if nargin<3,seed=974958;end
if nargin<4,layout=8;end
if nargin<5,pulse=true;end
assert(any(strcmp(mode,{'auto','batch','native','host'})));
root=fileparts(mfilename('fullpath'));addpath(root,fullfile(root,'native'),fullfile(root,'tests'));
folder=tempname(root);[ok,msg]=mkdir(folder);assert(ok,'%s',msg);
fault=logical(outage34(seed));
engine='MATLAB';if exist('OCTAVE_VERSION','builtin'),engine='GNU Octave';end
e=struct('engine',engine,'version',version,'host','Not requested','orders',192,'fleet',fleet,...
    'seed',seed,'layout',layout,'outages',fault,'pulse',logical(pulse),'tickSeconds',2);
fprintf('AisleLab 35 | %s %s | %s\n',engine,version,folder);
fprintf('Method      orders/100 ticks   Wh/order   urgent s   plain P95 s   P99 s    max s    utility   checks   steps\n');
for m={'Neural34','Hard34','Neural35','Bias35','Fixed34','Fixed35'}
    method=m{1};c=config261(fleet,seed,method,fault,[],layout);
    c.pulse=logical(pulse);
    if pulse,c.release(c.release>=8 & c.release<52)=52;end
    r=result261(c);
    v=audit261(r.K,r.X,r.c,r.U);
    a=r.stats;e.(method)=a;
    assert(v.jobs==192 && v.finish==a.finish && abs(v.whPerOrder-a.wh)<1e-8);
    fprintf('%-10s     %8.3f         %6.3f    %7.2f     %5d       %5d    %5d    %9.3f    %d     %4d\n',...
        method,a.rate,a.wh,2*a.rush,2*a.ordinary,2*a.p99,2*a.maximum,a.utility,a.reviews,a.steps);
    writeLog(fullfile(folder,[method '.csv']),r.K);
    switch method
        case 'Neural34',ref=r;
        case 'Neural35',test=r;
        case 'Fixed35',checked=r;
    end
end
assert(test.stats.steps==0 && ref.stats.steps==0);
assert(isequal(ref.c.release,test.c.release) && isequal(ref.c.pick,test.c.pick));
e.reviewTicks=find(checked.U(end-5,:)==2)-1;
for tick=e.reviewTicks
    e.(sprintf('review%d',tick))=review31(checked,tick);
end
e.firstTick=find(any(test.U(3:2+fleet,:)>0,1),1)-1;
e.firstBatch=review31(test,e.firstTick);
ix=find(any(test.U(3:2+fleet,:)>0,1) & test.K(:,1)'>=52,1);
if ~isempty(ix)
    e.spikeTick=ix-1;
    e.spikeBatch=review31(test,e.spikeTick);
end
levels=zeros(size(test.K,1),1)-1;residuals=zeros(numel(levels),16);
for k=find(any(test.U(3:2+fleet,:)>0,1))
    [~,d]=control261(test.X(:,k),test.c);levels(k)=d.level33;residuals(k,:)=d.residual34;
end
e.routeTicks=find(levels>=0)-1;e.routeLevels=levels(levels>=0);
e.residualPrices=residuals(levels>=0,:);
show261(ref,test,[],fullfile(folder,'dispatch.svg'));
if strcmp(mode,'auto')||strcmp(mode,'host'),e.host='Pending';end
writeProof(folder,e);
if ~strcmp(mode,'batch')
    try
        show261(ref,test);drawnow;
    catch problem
        warning('Aisle35:Display','Open dispatch.svg instead. %s',problem.message);
    end
end
if strcmp(e.host,'Pending')
    try
        [mdl,~,~,v]=build_aisle261(test.c);
        check_logs261(v.time,v.states,v.actions,v.kpis,test.X,test.U,test.K);
        audit261(v.kpis,v.states.',test.c,v.actions.');
        e.host='Simulink normal mode verified';e.model=mdl;
        e.comparedSamples=v.samples;e.comparedStates=v.nStates;e.comparedActions=v.nActions;
        e.maxActionError=v.maxActionError;e.maxKpiError=v.maxKpiError;
        writeLog(fullfile(folder,'simulink-kpis.csv'),v.kpis);
    catch problem
        if strcmp(mode,'host') || ~strcmp(problem.identifier,'Aisle261:SimulinkRequired')
            e.host='Failed';e.hostError=problem.identifier;writeProof(folder,e);rethrow(problem);
        end
        e.host='Unavailable. Native results only.';
    end
    writeProof(folder,e);
    if isfield(e,'model'),open_system(e.model);set_param(e.model,'ZoomFactor','FitSystem');end
end
run=struct('ref',ref,'test',test,'checked',checked,'folder',folder,'proof',e);
fprintf('%s | %s\n',e.host,fullfile(folder,'evidence.json'));
end

function writeLog(file,K)
fid=fopen(file,'wt');assert(fid>=0);guard=onCleanup(@()fclose(fid)); %#ok<NASGU>
fprintf(fid,'tick,pending,shipped,capacity,active,qc,packing,minSocPct,totalWh,waitTicks,lastExit\n');
fprintf(fid,['%.15g' repmat(',%.15g',1,10) '\n'],K.');
end
function writeProof(folder,e)
fid=fopen(fullfile(folder,'evidence.json'),'wt');assert(fid>=0);
guard=onCleanup(@()fclose(fid)); %#ok<NASGU>
fprintf(fid,'%s\n',jsonencode(e));
end
