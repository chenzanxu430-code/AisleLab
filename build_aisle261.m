function [mdl,simout,K,check] = build_aisle261(varargin)
% BUILD_AISLE261  Generate, simulate and verify a warehouse feedback model.
%   [mdl,out,K,check] = build_aisle261(128,974958,'Neural35',false,[],8);
%   open_system(mdl)
%
% Arguments and reference K are identical to aisle261. Each run saves a
% fresh model beside this file only after all logs agree. The generated
% model requires the accompanying native folder on the MATLAB path.
% Only the scenario and initial condition go into the model workspace.
root = fileparts(mfilename('fullpath'));
addpath(fullfile(root,'native'));
if exist('OCTAVE_VERSION','builtin')
    error('Aisle261:SimulinkRequired',...
        'Use MATLAB with Simulink to build the model. Run aisle261 for native simulation.');
end
% Ask the host to load the actual library. A file or license probe alone
% cannot confirm a usable installation, including in MATLAB Online.
try
    load_system('simulink');
catch problem
    error('Aisle261:SimulinkRequired','Could not load Simulink. %s',problem.message);
end
[K,X,c,U] = aisle261(varargin{:});
stem = sprintf('Aisle35_%s_L%d_N%d_S%d_D%d',c.mode,c.layout,c.n,c.seed,c.disturb);
mdl = fresh_name(root,stem);
file = fullfile(root,[mdl '.slx']);
new_system(mdl);
try
    set_param(mdl,'SolverType','Fixed-step','Solver','FixedStepDiscrete',...
        'FixedStep','2','StartTime','0','StopTime',num2str(2*(size(X,2)-1)),...
        'SimulationMode','normal','ReturnWorkspaceOutputs','on','SaveOutput','off',...
        'SaveTime','on','TimeSaveName','t261','LimitDataPoints','off');
    ws = get_param(mdl,'ModelWorkspace');
    assignin(ws,'C261',c);
    assignin(ws,'initial261',c.x0(:));
    draw_loop(mdl,c);
    simout = sim(mdl);
    check = check_logs261(simout.get('t261'),simout.get('states261'),...
        simout.get('actions261'),simout.get('kpis261'),X,U,K);
    % Verify what is shown by the state tap. Each review is visible one
    % sample after its command. Never increment on repeated block reads.
    budget=check.states(:,[c.nx-2 c.nx-1]);
    spent=[double(check.actions(:,end-5)==2) check.actions(:,end-6)];
    assert(all(budget(1,:)==0) && all(spent(end,:)==0) && ...
        isequal(diff(budget,1,1),spent(1:end-1,:)), ...
        'The simulated review counters disagree with the policy history.');
    check.reviews=budget(end,1);check.branchSteps=budget(end,2);
    if isfile(file) || isfile(fullfile(root,[mdl '.mdl']))
        error('Aisle261:FileExists','Another file appeared during validation. Refusing to overwrite it.');
    end
    save_system(mdl,file);
    check.file = file;
    check.host = 'Simulink normal mode';
    fprintf('PASS Simulink | %d samples | %d states | %d actions | 11 KPIs\n%s\n',...
        check.samples,check.nStates,check.nActions,file);
    fprintf('Policy %s | layout %d | %d reviews | %d branch steps\n',...
        c.mode,c.layout,check.reviews,check.branchSteps);
catch problem
    if bdIsLoaded(mdl), close_system(mdl,0); end
    rethrow(problem);
end
if nargout==0
    open_system(mdl);
    set_param(mdl,'ZoomFactor','FitSystem');
end
end

function name = fresh_name(root,stem)
name = stem;
i = 1;
while bdIsLoaded(name) || isfile(fullfile(root,[name '.slx'])) || ...
        isfile(fullfile(root,[name '.mdl'])) || ~isempty(which(name))
    i = i+1;
    name = sprintf('%s_v%d',stem,i);
end
end

function draw_loop(mdl,c)
% The sensor sends the same sample to the policy and plant. The metrics
% tap uses the original state so its convention matches the native loop.
origin=sprintf('Synthetic seed %d',c.seed);
if c.retail,origin=sprintf('UCI window %d',c.seed-972000);end
if isfield(c,'pulse') && c.pulse,origin=[origin ' pulse'];end
faults='No outages';if c.disturb,faults='Scheduled outages';end
header = sprintf('%s     |     %s     |     Layout %d (%d x %d)     |     %d robots     |     %d orders     |     %s',...
    c.mode,origin,c.layout,c.W,c.H,c.n,c.J,faults);
note(mdl,'AisleLab 35     Warehouse dispatch and service',40,15,16);
note(mdl,header,40,54,11);
note(mdl,'One tick = 2 s     |     Observe dock charge, choose a batch, advance the plant, then store the next state.',40,94,11);
add_block('simulink/Discrete/Unit Delay',[mdl '/Fleet state'],...
    'InitialCondition','initial261','SampleTime','2',...
    'Position',[90 180 155 230],'BackgroundColor','lightBlue');
role_block(mdl,'Dock measurements',1,[285 177 440 233],'lightBlue');
role_block(mdl,'Dispatch policy',2,[585 282 735 338],'[0.69,0.92,0.79]');
add_block('simulink/Signal Routing/Mux',[mdl '/Observation and command'],...
    'Inputs','2','Position',[855 170 861 310],'ShowName','off');
role_block(mdl,'Warehouse plant',3,[955 212 1110 268],'orange');
log_block(mdl,'State history','states261',[285 286 440 334]);
log_block(mdl,'Action history','actions261',[955 336 1110 384]);
wire(mdl,'Fleet state','Dock measurements');
wire(mdl,'Dock measurements','Observation and command',1);
wire(mdl,'Dock measurements','Dispatch policy');
wire(mdl,'Dispatch policy','Observation and command',2);
wire(mdl,'Observation and command','Warehouse plant');
wire(mdl,'Fleet state','State history');
wire(mdl,'Dispatch policy','Action history');
% Route feedback above the feedforward row, independent of auto-layout.
src = get_param([mdl '/Warehouse plant'],'PortHandles');
dst = get_param([mdl '/Fleet state'],'PortHandles');
p = get_param(src.Outport(1),'Position');
q = get_param(dst.Inport(1),'Position');
add_line(mdl,[p;1160 p(2);1160 140;40 140;40 q(2);q]);

note(mdl,'Service indicators     |     sampled before dispatch',40,407,11);
role_block(mdl,'Measure fleet',4,[285 512 440 568],'lightBlue');
log_block(mdl,'All indicators','kpis261',[585 422 735 466]);
wire(mdl,'Fleet state','Measure fleet');
wire(mdl,'Measure fleet','All indicators');
gauge(mdl,'Order counts','Pending and shipped','[2 3]',540,'Measure fleet',11);
gauge(mdl,'Service counts','Active robots, QC and pack','[5 6 7]',640,'Measure fleet',11);
gauge(mdl,'Energy totals','Minimum SOC (%) and total Wh','[8 9]',740,'Measure fleet',11);
% Review work is carried by the feedback state, separate from the 11 KPIs.
gauge(mdl,'Verification budget','Reviews and branch steps', ...
    sprintf('[%d %d]',c.nx-2,c.nx-1),840,'Fleet state',c.nx);
if any(strcmp(c.mode,{'Verify28','Fixed28','Fixed29','Fixed30','Fixed31'}))
    note(mdl,'A review starts from the current fleet state.',235,616,10);
    if strcmp(c.mode,'Fixed31')
        note(mdl,'Both branches resume Adaptive31.',235,641,9);
    elseif strcmp(c.mode,'Fixed30')
        note(mdl,'Both branches resume Dynamic30.',235,641,9);
    elseif strcmp(c.mode,'Fixed29')
        note(mdl,'Both branches resume Direct29.',235,641,9);
    else
        note(mdl,'Simulate A and B, then follow Flow in both.',235,641,9);
    end
    note(mdl,'Switch only if utility rises and none of the',235,662,9);
    note(mdl,'four service and energy metrics worsens.',235,682,9);
end
note(mdl,'Energy includes charging losses and workstation power.',235,730,9);
if strcmp(c.mode,'Fixed35')
    caption='Up to two reviews, protecting six metrics.';
    note(mdl,'Throughput, energy and urgent delay',235,615,10);
    note(mdl,'Normal delay at P95, P99 and maximum',235,638,10);
elseif strcmp(c.mode,'Neural35')
    caption='Neural pricing with no extra rollouts.';
elseif strcmp(c.mode,'Verify28')
    caption='Learned timing selects up to two reviews.';
elseif strcmp(c.mode,'Adaptive31')
    caption='Burst-aware prices, no reviews.';
elseif strcmp(c.mode,'Dynamic30')
    caption='Per-order dynamic pricing, no reviews.';
elseif strcmp(c.mode,'Direct29')
    caption='Neural bidding from the first batch, no reviews.';
elseif any(strcmp(c.mode,{'Fixed28','Fixed29','Fixed30','Fixed31'}))
    caption='The first two eligible batches receive a review.';
elseif strcmp(c.mode,'Gate28')
    caption='The model chooses A or B in the final window.';
else
    caption='No extra simulation for unreviewed decisions.';
end
note(mdl,caption,235,812,10);
note(mdl,'Each branch step advances one hypothetical state.',235,838,9);
note(mdl,'The display includes both branches through the prior tick.',235,861,9);
end

function role_block(mdl,label,role,rect,color)
add_block('simulink/User-Defined Functions/Level-2 MATLAB S-Function',...
    [mdl '/' label],'FunctionName','block261',...
    'Parameters',sprintf('C261,%d',role),'BackgroundColor',color,'Position',rect);
end

function wire(mdl,from,to,in)
if nargin<4,in=1;end
add_line(mdl,[from '/1'],sprintf('%s/%d',to,in),'autorouting','on');
end

function log_block(mdl,label,var,rect)
add_block('simulink/Sinks/To Workspace',[mdl '/' label],...
    'VariableName',var,'SaveFormat','Array','MaxDataPoints','inf',...
    'Decimation','1','Position',rect);
end

function gauge(mdl,source,label,indices,y,upstream,width)
add_block('simulink/Signal Routing/Selector',[mdl '/' source],...
    'InputPortWidth',num2str(width),'IndexParamArray',{indices},'Position',[585 y-23 735 y+23]);
add_block('simulink/Sinks/Display',[mdl '/' label],'Position',[940 y-30 1110 y+30]);
wire(mdl,upstream,source);
wire(mdl,source,label);
end

function note(mdl,txt,x,y,sz)
a = Simulink.Annotation(mdl,txt);
a.FontSize = sz;
if sz>10,a.FontWeight='bold';end
r = a.Position;
a.Position = [x y x+r(3)-r(1) y+r(4)-r(2)];
end

