function c = config36(n,seed,layout,pulse,method)
%CONFIG36 Frozen demand and pricing, with a separate review controller.
here=fileparts(mfilename('fullpath')); root=fileparts(fileparts(here));
addpath(root,fullfile(root,'native'),here);
assert(ismember(n,[32 128]) && seed>=972001 && seed<=974958 && seed==fix(seed));
assert(isscalar(pulse) && ismember(pulse,[0 1]));
method=char(method);
assert(any(strcmp(method,{'Fixed35','Cache36','Carry36'})));
c=config261(n,seed,'Neural35',outage34(seed),[],layout);
c.mode=method; c.pulse=logical(pulse);
if pulse,c.release(c.release>=8 & c.release<52)=52;end
% Memory counters followed by two checkpoints and the chosen terminal state.
c.nm36=6+3*c.nx;
c.fields36={'tick','eligibleIndex','review','hit','miss','aSteps','bSteps',...
    'credit','spent','remaining','complete','sixPass','guardPass','takeA',...
    'maxUrgentDelay','maxOrdinaryDelay','skip','clearB','utilityDelta'};
c.nd36=numel(c.fields36);
end
