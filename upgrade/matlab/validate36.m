function report=validate36(n,seed,layout,pulse,method)
%VALIDATE36 Build, run, save, reopen and rerun the two feedback loops.
%   addpath('upgrade/matlab')
%   report=validate36(128,974230,8,true);
%   report=validate36(128,974230,8,true,'Carry36');
% Each model gets a fresh name. Outputs stay beside this function.
if nargin<1,n=128;end
if nargin<2,seed=974230;end
if nargin<3,layout=8;end
if nargin<4,pulse=true;end
if nargin<5,methods={'Cache36','Carry36'};else,methods={char(method)};end
if exist('OCTAVE_VERSION','builtin')
    error('Aisle36:Host','Use MATLAB with Simulink for this entry. Native testing uses test36.');
end
load_system('simulink');
folder=fileparts(mfilename('fullpath'));
for i=1:numel(methods)
    r=case36(n,seed,layout,pulse,methods{i});
    report(i)=buildAndRun(folder,r); %#ok<AGROW>
end
end

function summary=buildAndRun(folder,r)
c=r.c;stem=sprintf('Aisle36_%s_L%d_N%d_S%d_P%d',c.mode,c.layout,c.n,c.seed,c.pulse);
mdl=stem; suffix=1;
while bdIsLoaded(mdl) || ~isempty(which(mdl)) || ...
        ~isempty(dir(fullfile(folder,[mdl '.*']))) || ...
        ~isempty(dir(fullfile(folder,[mdl '_*.csv'])))
    suffix=suffix+1;mdl=sprintf('%s_v%d',stem,suffix);
end
file=fullfile(folder,[mdl '.slx']);
new_system(mdl);
try
    set_param(mdl,'SolverType','Fixed-step','Solver','FixedStepDiscrete',...
        'FixedStep','2','StartTime','0','StopTime',num2str(2*r.stats.clear),...
        'SimulationMode','normal','ReturnWorkspaceOutputs','on','SaveOutput','off',...
        'SaveTime','on','TimeSaveName','time36','LimitDataPoints','off');
    ws=get_param(mdl,'ModelWorkspace');
    assignin(ws,'C36',c);
    assignin(ws,'fleetInitial36',c.x0(:));
    assignin(ws,'cacheInitial36',zeros(c.nm36,1));
    draw(mdl,c);
    verify(sim(mdl),r);
    assert(~isfile(file),'Another model appeared during validation.');
    save_system(mdl,file);
    close_system(mdl,0);
    load_system(file);
    assert(strcmpi(get_param(mdl,'SimulationMode'),'normal'));
    out=sim(mdl);
    check=verify(out,r);
    host=struct('engine','Simulink','version',version,'model',mdl,'mode','normal',...
        'reopened',true,'samples',check.samples,'states',check.nStates,...
        'actions',check.nActions,'indicators',11,'cacheWidth',c.nm36,...
        'diagnosticWidth',c.nd36,'matchedStates',check.stateMatch,...
        'matchedCache',true,'matchedDiagnostics',true,...
        'maxActionError',check.maxActionError,'maxKpiError',check.maxKpiError);
    r.X=check.states.';r.U=check.actions.';r.K=check.kpis;
    summary=export36(r,folder,mdl,host);
    close_system(mdl,0);
    fprintf('REOPEN PASS %s | %d samples | steps %d of %d | hits %d | credit left %d\n',...
        mdl,check.samples,r.stats.steps,r.stats.fixedBudget,r.stats.hits,r.stats.remaining);
catch problem
    if bdIsLoaded(mdl),close_system(mdl,0);end
    rethrow(problem);
end
end

function check=verify(out,r)
check=check_logs261(out.get('time36'),out.get('states36'),out.get('actions36'),...
    out.get('indicators36'),r.X,r.U,r.K);
assert(isequal(out.get('memory36'),r.memory.'),'Cache feedback mismatch.');
d=out.get('diagnostics36');
assert(isequal(d,r.diagnostics.'),'Budget diagnostic mismatch.');
charged=check.actions(:,end-6);
assert(isequal(charged,d(:,6)+d(:,7)) && all(d(:,9)<=d(:,8)));
assert(isequal(diff(check.states(:,end-1)),charged(1:end-1)));
assert(isequal(diff(check.states(:,end-2)),double(check.actions(1:end-1,end-5)==2)));
end

function draw(m,c)
note(m,'AisleLab 36     |     Warehouse service and review budget',28,14,16);
note(m,sprintf('%s     |     Layout %d     |     %d robots     |     Window %d     |     2 s per sample',...
    c.mode,c.layout,c.n,c.seed),28,58,11);
delay(m,'Fleet state','fleetInitial36',[52 166 130 212]);
role(m,'Observe fleet',1,[240 162 378 216],'lightBlue');
add_block('simulink/User-Defined Functions/Level-2 MATLAB S-Function',...
    [m '/Dispatch and review'],'FunctionName','block36','Parameters','C36',...
    'BackgroundColor','[0.64,0.92,0.80]','Position',[507 253 683 352]);
add_block('simulink/Signal Routing/Mux',[m '/State and action'],...
    'Inputs','2','Position',[817 154 824 276],'ShowName','off');
role(m,'Warehouse plant',3,[931 187 1090 243],'orange');
delay(m,'Review memory','cacheInitial36',[257 352 351 400]);
sink(m,'State log','states36',[239 250 379 285]);
sink(m,'Action log','actions36',[932 284 1091 320]);
sink(m,'Memory log','memory36',[238 467 380 503]);
sink(m,'Review log','diagnostics36',[930 420 1093 455]);
role(m,'Service indicators',4,[240 571 378 622],'lightBlue');
sink(m,'Indicator log','indicators36',[501 579 683 616]);
wire(m,'Fleet state/1','Observe fleet/1');
wire(m,'Fleet state/1','State log/1');
wire(m,'Observe fleet/1','Dispatch and review/1');
wire(m,'Review memory/1','Dispatch and review/2');
wire(m,'Observe fleet/1','State and action/1');
wire(m,'Dispatch and review/1','State and action/2');
wire(m,'State and action/1','Warehouse plant/1');
wire(m,'Dispatch and review/1','Action log/1');
wire(m,'Dispatch and review/3','Review log/1');
wire(m,'Dispatch and review/2','Review memory/1');
wire(m,'Review memory/1','Memory log/1');
wire(m,'Fleet state/1','Service indicators/1');
wire(m,'Service indicators/1','Indicator log/1');
src=get_param([m '/Warehouse plant'],'PortHandles');
dst=get_param([m '/Fleet state'],'PortHandles');
p=get_param(src.Outport(1),'Position');q=get_param(dst.Inport(1),'Position');
add_line(m,[p;1150 p(2);1150 113;18 113;18 q(2);q]);
add_block('simulink/Signal Routing/Selector',[m '/Budget fields'],...
    'InputPortWidth',num2str(c.nd36),'IndexParamArray',{'[8 9 10]'},...
    'Position',[680 503 793 542]);
add_block('simulink/Sinks/Display',[m '/Saved spent remaining'],...
    'Position',[931 495 1093 570]);
wire(m,'Dispatch and review/3','Budget fields/1');
wire(m,'Budget fields/1','Saved spent remaining/1');
note(m,'Two explicit delays store the fleet and review memory. Only simulated branches populate future checkpoints.',29,674,10);
note(m,'Compare each eligible state before reuse. Additional simulation stops when the saved steps run out.',29,701,10);
end

function delay(m,label,initial,pos)
add_block('simulink/Discrete/Unit Delay',[m '/' label],'InitialCondition',initial,...
    'SampleTime','2','Position',pos,'BackgroundColor','lightBlue');
end
function role(m,label,id,pos,color)
add_block('simulink/User-Defined Functions/Level-2 MATLAB S-Function',[m '/' label],...
    'FunctionName','block261','Parameters',sprintf('C36,%d',id),'Position',pos,'BackgroundColor',color);
end
function sink(m,label,var,pos)
add_block('simulink/Sinks/To Workspace',[m '/' label],'VariableName',var,...
    'SaveFormat','Array','MaxDataPoints','inf','Decimation','1','Position',pos);
end
function wire(m,a,b)
add_line(m,a,b,'autorouting','on');
end
function note(m,txt,x,y,sz)
a=Simulink.Annotation(m,txt);a.FontSize=sz;
if sz>10,a.FontWeight='bold';end
p=a.Position;a.Position=[x y x+p(3)-p(1) y+p(4)-p(2)];
end
