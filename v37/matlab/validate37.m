function report=validate37(n,seed,layout,pulse,method)
%VALIDATE37 Build, run, save, reopen and rerun the two feedback loops.
%   addpath('v37/matlab')
%   report=validate37(128,974230,8,true);
%   report=validate37(128,974230,8,true,'Main37');
% Each model gets a fresh name. Outputs stay beside this function.
if nargin<1,n=128;end
if nargin<2,seed=974230;end
if nargin<3,layout=8;end
if nargin<4,pulse=true;end
if nargin<5,methods={'Fixed35','Carry36','Main37'};else,methods={char(method)};end
if exist('OCTAVE_VERSION','builtin')
    error('Aisle37:Host','Use MATLAB with Simulink for this entry. Native testing uses test37.');
end
load_system('simulink');
folder=fileparts(mfilename('fullpath'));
for i=1:numel(methods)
    r=case37(n,seed,layout,pulse,methods{i});
    report(i)=buildAndRun(folder,r); %#ok<AGROW>
end
end

function summary=buildAndRun(folder,r)
c=r.c;stem=sprintf('Aisle37_%s_L%d_N%d_S%d_P%d',c.mode,c.layout,c.n,c.seed,c.pulse);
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
        'SaveTime','on','TimeSaveName','time37','LimitDataPoints','off');
    ws=get_param(mdl,'ModelWorkspace');
    assignin(ws,'C37',c);
    assignin(ws,'fleetInitial37',c.x0(:));
    assignin(ws,'cacheInitial37',zeros(c.nm37,1));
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
        'actions',check.nActions,'indicators',11,'cacheWidth',c.nm37,...
        'diagnosticWidth',c.nd37,'matchedStates',check.stateMatch,...
        'matchedCache',true,'matchedDiagnostics',true,...
        'maxActionError',check.maxActionError,'maxKpiError',check.maxKpiError);
    r.X=check.states.';r.U=check.actions.';r.K=check.kpis;
    summary=export37(r,folder,mdl,host);
    close_system(mdl,0);
    fprintf('REOPEN PASS %s | %d samples | steps %d | last exit %d s | urgent mean %.2f s | %.5f Wh/order\n',...
        mdl,check.samples,r.stats.steps,2*r.stats.finish,2*r.stats.rush,r.stats.wh);
catch problem
    if bdIsLoaded(mdl),close_system(mdl,0);end
    rethrow(problem);
end
end

function check=verify(out,r)
check=check_logs261(out.get('time37'),out.get('states37'),out.get('actions37'),...
    out.get('indicators37'),r.X,r.U,r.K);
assert(isequal(out.get('memory37'),r.memory.'),'Cache feedback mismatch.');
d=out.get('diagnostics37');
assert(isequal(d,r.diagnostics.'),'Budget diagnostic mismatch.');
charged=check.actions(:,end-6);
assert(isequal(charged,d(:,6)+d(:,7)) && all(d(:,9)<=d(:,8)));
assert(isequal(diff(check.states(:,end-1)),charged(1:end-1)));
assert(isequal(diff(check.states(:,end-2)),double(check.actions(1:end-1,end-5)==2)));
assert(isequal(d(:,24),cumsum(double(d(:,6)>0)+double(d(:,7)>0))));
assert(isequal(d(:,25),r.c.stepLimit37-cumsum(charged)));
assert(max(d(:,24))<=r.c.branchLimit37 && min(d(:,25))>=0);
idx=d(:,2)==3 & d(:,11)==1;
if any(idx)
    if r.c.adapt37
        limit=min(12,max(0,2*d(idx,23))+floor(d(idx,21)/8));
        allowed=d(idx,22)<=d(idx,21);
    else
        limit=5;allowed=true;
    end
    assert(isequal(d(idx,20),limit));
    assert(all(d(idx,13)==(allowed & d(idx,15)==0 & d(idx,16)<=limit)));
end
end

function draw(m,c)
note(m,'AisleLab 37     |     Dispatch under changing demand',28,14,16);
note(m,sprintf('%s     |     Layout %d     |     %d robots     |     Window %d     |     2 s per sample',...
    c.mode,c.layout,c.n,c.seed),28,58,11);
delay(m,'Fleet state','fleetInitial37',[52 166 130 212]);
role(m,'Observe fleet',1,[240 162 378 216],'lightBlue');
add_block('simulink/User-Defined Functions/Level-2 MATLAB S-Function',...
    [m '/Dispatch and review'],'FunctionName','block37','Parameters','C37',...
    'BackgroundColor','[0.64,0.92,0.80]','Position',[507 253 683 352]);
add_block('simulink/Signal Routing/Mux',[m '/State and action'],...
    'Inputs','2','Position',[817 154 824 276],'ShowName','off');
role(m,'Warehouse plant',3,[931 187 1090 243],'orange');
delay(m,'Review memory','cacheInitial37',[257 352 351 400]);
sink(m,'State log','states37',[239 250 379 285]);
sink(m,'Action log','actions37',[932 284 1091 320]);
sink(m,'Memory log','memory37',[238 467 380 503]);
sink(m,'Review log','diagnostics37',[930 420 1093 455]);
role(m,'Service indicators',4,[240 571 378 622],'lightBlue');
sink(m,'Indicator log','indicators37',[501 579 683 616]);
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
    'InputPortWidth',num2str(c.nd37),'IndexParamArray',{'[8 9 10]'},...
    'Position',[680 503 793 542]);
add_block('simulink/Sinks/Display',[m '/Saved spent remaining'],...
    'Position',[931 495 1093 570]);
wire(m,'Dispatch and review/3','Budget fields/1');
wire(m,'Budget fields/1','Saved spent remaining/1');
add_block('simulink/Signal Routing/Selector',[m '/Compute cap'],...
    'InputPortWidth',num2str(c.nd37),'IndexParamArray',{'[24 25]'},...
    'Position',[704 590 799 630]);
add_block('simulink/Sinks/Display',[m '/Branches used and steps left'],...
    'Position',[931 599 1093 654]);
wire(m,'Dispatch and review/3','Compute cap/1');
wire(m,'Compute cap/1','Branches used and steps left/1');
note(m,'Four simulated branches and 800 steps per episode. Both the plant state and the forecast memory use explicit delays.',29,704,10);
if c.adapt37
    txt='The third review scales the ordinary delay limit with gains in last exit and total time. Urgent orders may lose no time at this review.';
elseif c.fixed37
    txt='Fixed35 reference. Two independent comparisons use up to four simulated branches.';
else
    txt='The third review permits up to five ticks of ordinary delay. Urgent orders may lose no time at this review.';
end
note(m,txt,29,730,10);
end

function delay(m,label,initial,pos)
add_block('simulink/Discrete/Unit Delay',[m '/' label],'InitialCondition',initial,...
    'SampleTime','2','Position',pos,'BackgroundColor','lightBlue');
end
function role(m,label,id,pos,color)
add_block('simulink/User-Defined Functions/Level-2 MATLAB S-Function',[m '/' label],...
    'FunctionName','block261','Parameters',sprintf('C37,%d',id),'Position',pos,'BackgroundColor',color);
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
