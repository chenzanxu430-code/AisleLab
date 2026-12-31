function fig=show261(ref,test,tick,svgPath)
%SHOW261 Compare two completed runs and inspect their recorded decisions.
%   show261(ref,test) opens at a changed decision where available.
%   show261(ref,test,tick) starts at a selected simulation tick.
%   show261(ref,test,[],'snapshot.svg') writes a standalone vector figure.
%   Click either time axis. Left/right step, up/down visit differing proposals.
%   Page Up/Down jump to the next/previous review.
%   The map shows fixed resources and open requests, never guessed poses.
%
%   X(:,t+1) is the state before action U(:,t+1). KPIs above the plots
%   describe the whole run. The clocks of the two histories are independent.
%   V30 and V31 can price each order separately. The card follows the order selected
%   for the displayed vehicle. A/B badges require a logged
%   difference in the two proposals of the test controller at that tick.
%   Review counters include the displayed decision. Branch steps count
%   simulated samples spent exploring both continuations, never CPU time.
%   V31 compares the selected order's pressure before the gate with the
%   actual network input. The peak counts arrivals at a single tick over
%   the 84 ticks ending at the displayed batch. The historical release
%   curve summarizes the logged scenario only for this offline viewer.
fig=[];
c=test.c;
assert(pulse261(c)==pulse261(ref.c),'Pulse and ordinary releases are distinct scenarios.');
assert(c.n==ref.c.n && c.J==ref.c.J && c.seed==ref.c.seed && ...
    c.layout==ref.c.layout && c.retail==ref.c.retail && ...
    c.W==ref.c.W && c.H==ref.c.H && isequal(c.walls,ref.c.walls) && ...
    isequal(c.home,ref.c.home) && isequal(c.q,ref.c.q) && isequal(c.b,ref.c.b) && ...
    c.disturb==ref.c.disturb && isequal(c.pick,ref.c.pick) && ...
    isequal(c.kg,ref.c.kg) && isequal(c.bms,ref.c.bms) && ...
    isequal(c.release,ref.c.release) && isequal(c.rush,ref.c.rush), ...
    'Compare controllers on the same scenario.');
for trace={ref,test}
    h=trace{1};
    assert(isequal(size(h.U),[9+4*c.n size(h.K,1)]) && ...
        isequal(size(h.X),[9+10*c.n+c.J size(h.K,1)]) && ...
        size(h.K,2)==11 && h.K(end,3)==c.J && h.K(end,5)==0 && ...
        isequal(h.K(:,1),(0:size(h.K,1)-1)') && ...
        isequal(h.X(1,:),h.K(:,1)'),'Expected a complete action history.');
    increments=[double(h.U(end-5,:)==2);h.U(end-6,:)];
    assert(all(h.X(end-2:end-1,1)==0) && all(increments(:,end)==0) && ...
        isequal(diff(h.X(end-2:end-1,:),1,2),increments(:,1:end-1)), ...
        'Review totals must match the decisions and rollout lengths.');
end
flag=test.U(end-5,:);
dispatch=any(test.U(3:2+c.n,:)>0,1);
assert(all(dispatch(flag>0)),'A differing pair requires a logged dispatch.');
changes=logical(test.U(end-2,:));
% A review override is relative to the plan used before verification.
overrides=overrides261(test);
events=find(flag>0)-1;
reviews=find(flag==2)-1;
horizon=max(test.K(end,1),ref.K(end,1));
if nargin<3 || isempty(tick)
    options=find(overrides);
    if isempty(options), options=find(flag==2); end
    if isempty(options) && strcmp(c.mode,'Gate28'),options=find(flag>0 & ~changes);end
    if isempty(options) && is31(c)
        % Select a batch near the largest recorded group of simultaneous
        % releases. This choice is only for the initial offline view.
        counts=accumarray(c.release+1,1);
        [~,burst]=max(counts);
        window=find(dispatch & test.K(:,1)'>=burst-1 & test.K(:,1)'<burst-1+84);
        candidates=window(flag(window)>0);
        if isempty(candidates),candidates=window;end
        if ~isempty(candidates)
            [~,j]=min(abs(candidates-burst-28));
            options=candidates(j);
        end
    end
    if isempty(options), options=find(changes); end
    if isempty(options), options=find(flag>0); end
    if isempty(options) && (is31(c) || isfield(c,'net30') || isfield(c,'net29')),options=find(dispatch);end
    if isempty(options), tick=round(horizon/2);
    else
        [~,closest]=min(abs(options-1-0.44*horizon));
        tick=options(closest)-1;
    end
end
assert(isscalar(tick) && isfinite(tick) && tick==floor(tick) && tick>=0 && ...
    tick<=horizon,'Tick must be within the logged comparison interval.');
if nargin<4, svgPath=''; end
isOct=exist('OCTAVE_VERSION','builtin')~=0;
if ~isempty(svgPath)
    svgPath=char(svgPath);
    [~,~,ext]=fileparts(svgPath);
    assert(strcmpi(ext,'.svg'),'Use an .svg output path.');
    writevector261(ref,test,tick,horizon,svgPath);
    return
end
try
    sz=get(0,'ScreenSize');
    scale=min([1 max(.6,(sz(3)-76)/1344) max(.6,(sz(4)-138)/842)]);
    wh=round(scale*[1344 842]);
    pos=[max(10,round((sz(3)-wh(1))/2)) max(35,round((sz(4)-wh(2))/2)) wh];
    fig=figure('Name','AisleLab 35   |   Dispatch comparison', ...
        'NumberTitle','off','Color',[.93 .95 .97], 'MenuBar','none', ...
        'ToolBar','none','Units','pixels','Position',pos);
catch err
    % Some headless Octave installations list a toolkit whose shared
    % libraries cannot load. Only fall back for initial figure creation.
    if ~isOct, rethrow(err); end
    fallback=[tempname(pwd) '.svg'];
    show261(ref,test,tick,fallback);
    fprintf('Figure unavailable (%s). Saved %s\n',err.message,fallback);
    return
end
ax=axes('Parent',fig,'Units','normalized','Position',[0 0 1 1], ...
    'Visible','off','YDir','reverse','XLim',[0 1344],'YLim',[0 842], ...
    'DataAspectRatio',[1 1 1],'NextPlot','add');
repaint();
set(fig,'WindowButtonDownFcn',@seek,'KeyPressFcn',@step);
if ~isOct, set(fig,'SizeChangedFcn',@refit); end

    function repaint()
        cla(ax);
        render261(ref,test,tick,horizon,ax,-1);
        setappdata(fig,'AisleLabTick',tick);
    end
    function refit(~,~)
        % Keep the same artwork and only update text on resize.
        dims=getpixelposition(ax);
        k=max(.01,min(dims(3)/1344,dims(4)/842));
        objs=findobj(ax,'Type','text');
        for j=1:numel(objs)
            original=get(objs(j),'UserData');
            if isscalar(original), set(objs(j),'FontSize',k*original); end
        end
    end
    function seek(~,~)
        pt=get(ax,'CurrentPoint'); px=pt(1,1); py=pt(1,2);
        if py>=264 && py<=442 && px>=640 && px<=1280
            tick=round(horizon*(px-640)/640);
        elseif py>=760 && py<=809 && px>=52 && px<=1292
            tick=round(horizon*(px-52)/1240);
        else
            return
        end
        repaint();
    end
    function step(~,evt)
        switch evt.Key
            case 'leftarrow', tick=max(0,tick-1);
            case 'rightarrow', tick=min(horizon,tick+1);
            case 'downarrow', tick=max([0 events(events<tick)]);
            case 'uparrow', tick=min([horizon events(events>tick)]);
            case 'pagedown', tick=max([0 reviews(reviews<tick)]);
            case 'pageup', tick=min([horizon reviews(reviews>tick)]);
            case 'home', tick=0;
            case 'end', tick=horizon;
            otherwise, return
        end
        repaint();
    end
end

function writevector261(a,b,t,T,path)
% Avoid retaining the file handle in a shared graphics callback workspace.
% In particular the entire SVG must be readable before the caller exits.
fd=fopen(path,'w');
assert(fd~=-1,'Could not write the SVG output.');
closer=onCleanup(@() fclose(fd)); %#ok<NASGU>
render261(a,b,t,T,[],fd);
end

function render261(a,b,t,T,ax,fd)
% Both export modes consume exactly the same chart geometry and data.
svg=fd>=0;
if svg
    fprintf(fd,['<svg xmlns="http://www.w3.org/2000/svg" width="1344" height="842" ' ...
        'viewBox="0 0 1344 842">\n<title>AisleLab 35, %s vs %s, layout %d, seed %d, tick %d</title>\n'],...
        b.c.mode,a.c.mode,b.c.layout,b.c.seed,t);
    zoom=1;
else
    pixels=getpixelposition(ax);
    zoom=max(.01,min(pixels(3)/1344,pixels(4)/842));
end
ink='12324A'; muted='506A7C'; sea='007B70'; teal='12C5AB';
snow='FFFFFF'; bg='EDF3F6'; grid='DCE7ED'; navy='112E44'; slab='F1F6F8';
gold='C7541C'; indigo='6860BA'; light='ABBFCE'; sky='437ABA';
ia=min(t+1,size(a.K,1)); ib=min(t+1,size(b.K,1));
ka=a.K(ia,:); kb=b.K(ib,:); c=b.c;
x=b.X(:,ib); r=reshape(x(7:6+10*c.n),c.n,10);
jobs=x(7+10*c.n:6+10*c.n+c.J);
pending=(jobs==0 & c.release<=kb(1));
phase=r(:,1); outage=c.disturb && kb(1)>=72 && kb(1)<112;
slow=c.disturb && kb(1)>=42 && kb(1)<50;
flag=b.U(end-5,:); picked=b.U(end-2,:)>0;
titleA=char(a.c.mode); titleB=char(c.mode);
switched=overrides261(b);
learned=any(strcmp(titleB,{'Learn27','Guard27'}));
shadow=any(strcmp(titleB,{'Flow','Rule','FlowReview'}));
v28=any(strcmp(titleB,{'Gate28','Fixed28','Verify28'}));
v31=is31(c);v30=isfield(c,'net30') || v31;
pulse=pulse261(c);
priced=v30 || isfield(c,'net29');
fixedReview=any(strcmp(titleB,{'Fixed29','Fixed30','Fixed31','Fixed32','Fixed33','Fixed34','Fixed35'}));
dispatch=any(b.U(3:2+c.n,:)>0,1);
reviewed=x(end-2)+double(flag(ib)==2);
branchSteps=x(end-1)+b.U(end-6,ib);
% A common proposal also uses pricing. Never carry over an old choice
% when the latest priced dispatch has just one distinct assignment.
batch=find(dispatch(1:ib),1,'last');
pair=find(flag(1:ib)>0,1,'last');
if priced && ~isempty(batch)
    if flag(batch)==0,pair=[];end
    command=reshape(b.U(3:2+4*c.n,batch),c.n,4);
    arm=find(command(:,1)>0,1);
    countBatch=nnz(command(:,1)>0);
end
onPair=~isempty(pair) && pair-1==t;
if ~isempty(pair)
    inWindow=pair-1>=112 && pair-1>=max(c.release) && b.K(pair,2)<=16;
    choice=1+picked(pair);
    log=b.U(end-5:end,pair);
    command=reshape(b.U(3:2+4*c.n,pair),c.n,4);
    arm=find(command(:,1)==log(4+choice));
    assert(isscalar(arm) && command(arm,4)==choice, ...
        'Displayed plan must match the logged robot assignment.');
end
if priced && ~isempty(batch)
    [weights,slots,inputs,signal]=pricesAt261(b,batch,command,arm);
end
box(0,0,1344,842,bg);
box(0,0,1344,72,navy);
box([26 36 46],[24 24 24],[6 6 6],[24 15 24],teal);
box(36,43,6,5,snow);
label(65,36,'AisleLab',25,snow,1);
label(181,37,'35',16,teal,1);
box(218,18,1,36,'426178');
heading=[titleB '   vs   ' titleA];
label(244,36,heading,min(22,600/numel(heading)),snow,1);
gain=b.stats.utility-a.stats.utility;
if abs(gain)<1e-9, gain=0; end
gainTone='D4E5EF';
if gain>0, gainTone=teal; elseif gain<0, gainTone='FFB18D'; end
label(627,23,'FULL-RUN UTILITY CHANGE',12,'CBDFE9',1);
if abs(gain)>0 && abs(gain)<.005,changeText=sprintf('%+.2g',gain);
else,changeText=sprintf('%+.2f',gain);end
label(627,47,changeText,22,gainTone,1);
origin=sprintf('Synthetic   /   seed %d',c.seed);
if c.retail
    if c.seed>=972001,origin=sprintf('UCI Retail II   /   window %04d',c.seed-972000);
    elseif c.seed>=962001,origin=sprintf('UCI Retail II   /   window %04d',c.seed-962000);
    elseif c.seed>=952001,origin=sprintf('UCI Retail II   /   segment 7   /   %03d',c.seed-952000);
    elseif c.seed>=932001,origin=sprintf('UCI Retail II   /   window %04d',c.seed-932000);
    elseif c.seed>=912001,origin=sprintf('UCI Retail II   /   earlier year   /   day %03d',c.seed-912000);
    elseif c.seed>=812001,origin=sprintf('UCI V30 holdout   /   day %03d',c.seed-812000);
    elseif c.seed>=712001,origin=sprintf('UCI V29 holdout   /   day %02d',c.seed-712000);
    else,origin=sprintf('UCI Online Retail   /   day %02d',c.seed-612000);end
end
label(1318,24,sprintf('%s     /     Layout %d     /     %d robots', ...
    origin,c.layout,c.n),15,snow,1,'end');
condition='No outages';
if c.disturb,condition='Scheduled outages';end
profile='Original releases';if pulse,profile='Release pulse at T 52';end
label(1318,48,sprintf('%d orders   /   %s   /   %s   /   2 s per tick', ...
    c.J,condition,profile),14,'CBDFE9',0,'end');

% Whole-run values do not change when navigating the replay.
fields={'rate','wh','rush','ordinary'};
names={'THROUGHPUT','ENERGY PER ORDER','URGENT MEAN','STANDARD P95'};
units={'orders / 100 ticks','Wh','seconds','seconds'};
for z=1:4
    left=24+(z-1)*328;
    old=a.stats.(fields{z}); new=b.stats.(fields{z});
    if z>=3,old=2*old;new=2*new;end
    box(left,87,312,108,snow);
    label(left+17,109,names{z},13,muted,1);
    label(left+295,109,units{z},13,muted,0,'end');
    label(left+17,143,num261(new,z),28,sea,1);
    label(left+295,142,titleB,16,sea,1,'end');
    label(left+17,176,sprintf('%s   %s',titleA,num261(old,z)),15,muted,0);
    if old>0 && isfinite(new)
        change=100*(new/old-1); tone=sea;
        if abs(change)<0.005, tone=muted; change=0;
        elseif (change>0)~=(z==1), tone=gold; end
        label(left+295,176,sprintf('%+.2f%%',change),15,tone,1,'end');
    end
end
% Waiting pickups are spatially aggregated. A rush marker takes precedence.
box(24,210,536,507,snow);
label(43,237,sprintf('%s   /   Layout %d   /   %d x %d',titleB,c.layout,c.W,c.H),18,ink,1);
label(540,237,sprintf('T %d   /   %d s',kb(1),2*kb(1)),15,sea,1,'end');
pitch=min(493/c.W,400/c.H);
x0=292-pitch*c.W/2; y0=258;
box(x0-2,y0-2,c.W*pitch+4,c.H*pitch+4,slab);
cells(c.walls,.89,light);
cells(c.home,.47,'849DB1');
cells([c.q;c.b],.85,grid);
cells(c.q(r(phase==5,4)),.87,sky);
cells(c.b(r(phase==8,5)),.87,indigo);
if outage, cells(c.b(1:6),.87,gold); end
cells(unique(c.pick(pending)),.55,sea);
cells(unique(c.pick(pending & c.rush~=0)),.85,'E77517');
if onPair
    % Mark the two competing pickup sites. Adjacent sites share a
    % label, leaving the underlying grid legible where possible.
    sites=c.pick(b.U(end-1:end,pair));
    cx=x0+pitch*(c.X(sites)+.5); cy=y0+pitch*(c.Y(sites)+.5);
    if all(sites==sites(1))
        box(cx(1)-18,cy(1)-10,36,20,ink);
        label(cx(1),cy(1),'A/B',13,snow,1,'middle');
    else
        tags={'A','B'};
        if all(abs(diff([cx cy]))<22)
            gap=sign(cy(2)-cy(1)); if gap==0,gap=1;end
            ty=cy+[-15;15]*gap;
            for v=1:2,curve([cx(v) cx(v)],[cy(v) ty(v)],1.5,ink);end
        else, ty=cy; end
        for v=1:2
            hue=ink;
            if v==1+picked(pair), hue=sea; end
            box(cx(v)-10,ty(v)-10,20,20,hue);
            label(cx(v),ty(v),tags{v},14,snow,1,'middle');
        end
    end
elseif priced && dispatch(ib) && t==kb(1)
    target=c.pick(command(arm,1));
    cx=x0+pitch*(c.X(target)+.5); cy=y0+pitch*(c.Y(target)+.5);
    box(cx-9,cy-9,18,18,ink);
    box(cx-4,cy-4,8,8,teal);
end
legends={39,'Pick',sea; 114,'Urgent','E77517'; 207,'QC in use',sky; ...
    316,'Packing',indigo; 415,'Bay','849DB1'; 480,'Rack',light};
for z=1:size(legends,1)
    xx=legends{z,1};
    box(xx,671,10,10,legends{z,3});
    label(xx+15,676,legends{z,2},13,muted,0);
end
note='Fixed resources and open pickup sites. No robot poses inferred.';
if onPair
    if all(sites==sites(1)), origin='Same pickup site';
    else,origin='Two pickup sites';end
    note=sprintf('%s   /   AMR %d assigned to QC %d and packing %d.', ...
        origin,arm,command(arm,2),command(arm,3));
elseif priced && dispatch(ib) && t==kb(1)
    note=sprintf('AMR %d   /   Order %03d   /   QC %d   /   Packing %d', ...
        arm,command(arm,1),command(arm,2),command(arm,3));
end
tone=muted;
if outage, note='Outage   /   Packing stations 1 to 6 paused until T 112.'; tone=gold; end
if slow, note='Hold   /   Loaded travel to quality control paused until T 50.'; tone=gold; end
if t>kb(1), note='This run has ended. The map shows its final state.'; end
label(42,700,note,14,tone,0);

% Cumulative belt exits. The shorter run stays flat after its final sample.
box(576,210,744,251,snow);
label(598,237,'Order flow',19,ink,1);
arrival=accumarray(c.release+1,1,[T+1,1]);
released=cumsum(arrival);
plum='7C58A8';
box(738,231,11,11,plum);
label(757,237,sprintf('Released   %d',released(t+1)),15,plum,1);
box(936,231,11,11,light);
label(955,237,sprintf('%s   %d',titleA,ka(3)),15,muted,1);
box(1135,231,11,11,sea);
label(1154,237,sprintf('%s   %d',titleB,kb(3)),15,sea,1);
toX=@(time)640+640*(time/T);
toY=@(count)417-147*count/c.J;
if c.disturb
    box(toX([42 72]),270,640*[8 40]/T,147,'FCF0E5');
end
for count=linspace(0,c.J,5)
    yy=toY(count);
    curve([640 1280],[yy yy],1,grid);
    label(630,yy,sprintf('%d',count),13,muted,0,'end');
end
for time=round(linspace(0,T,6))
    label(toX(time),437,sprintf('T %d',time),13,muted,0,'middle');
end
% Draw the common release curve first and use true belt exits for each run.
% Include the step at zero explicitly because the first loads are released then.
ticks=find(arrival>0)-1;
cx=reshape([ticks ticks]',1,[]);levels=released(ticks+1);
cy=reshape([levels-arrival(ticks+1) levels]',1,[]);
curve(toX([cx T]),toY([cy c.J]),1.8,plum);
stair(a.K,4.5,light); stair(b.K,2.1,sea);
curve(toX([t t]),[263 425],1.2,ink);
box(toX(t)-4,toY(released(t+1))-4,8,8,plum);
box(toX(t)-6,toY(ka(3))-6,12,12,light);
box(toX(t)-4,toY(kb(3))-4,8,8,sea);

% Exclusive phase bins count every worker exactly once.
box(576,475,356,242,snow);
label(596,501,[titleB '   /   fleet'],18,ink,1);
label(912,501,sprintf('%d AMRs',c.n),14,muted,0,'end');
cut=outage & phase==8 & r(:,5)<=6;
locked=cut | (slow & phase==3);
qwait=phase==4 | phase==7;
busy=phase==5 | (phase==8 & ~cut);
legs=phase>0 & phase<10 & ~locked & ~qwait & ~busy;
bins=[sum(legs) sum(busy) sum(qwait | locked) sum(phase==10) sum(phase==0)];
assert(sum(bins)==c.n,'Unclassified robot phase.');
tones={sea,indigo,gold,sky,light};
cats={'Travel or load','At station','Queue or hold','Charging','Idle'};
xx=596;
for z=1:numel(bins)
    width=316*bins(z)/c.n;
    if width>0, box(xx,524,width,15,tones{z}); end
    xx=xx+width;
    xp=596+166*floor((z-1)/3); yp=561+26*mod(z-1,3);
    box(xp,yp-5,10,10,tones{z});
    label(xp+16,yp,cats{z},13,muted,0);
    label(xp+148,yp,sprintf('%d',bins(z)),14,ink,1,'end');
end
curve([596 912],[637 637],1,grid);
totals=[kb(2) sum(jobs>kb(1)) kb(8)];
captions={'Open orders','On belt','Min. charge'};
for z=1:3
    xp=596+(z-1)*111;
    label(xp,659,captions{z},13,muted,0);
    if z<3, msg=sprintf('%d',totals(z)); else, msg=sprintf('%.1f%%',totals(z)); end
    label(xp,688,msg,21,ink,1);
end

% The selected action is the whole proposal, not the displayed job alone.
box(946,475,374,242,snow);
if priced
    caption='Neural prices';
    if v30,caption='Order prices';end
    if v31,caption='Pressure & prices';end
    if isfield(c,'net33'),caption='Neural routing';end
    if strcmp(titleB,'Constant30'),caption='Constant prices';end
    if strcmp(titleB,'Frozen30'),caption='Frozen prices';end
    if strcmp(titleB,'Static29'),caption='Fixed prices';end
    if strcmp(titleB,'NoBid29'),caption='Fixed bids';end
    label(966,501,caption,18,ink,1);
    if isempty(batch)
        label(966,559,'Waiting for the first dispatch.',16,muted,0);
        label(966,588,'Prices are computed before matching.',14,muted,0);
    else
        timing='Last batch';
        if batch==t+1,timing='This batch';end
        label(1300,501,sprintf('%s   /   T %d',timing,batch-1),14,sea,1,'end');
        if isempty(pair)
            box(966,516,334,48,slab);
            label(978,530,sprintf('AMR %d   /   Order %03d',arm,command(arm,1)),15,ink,1);
            label(978,551,sprintf('QC %d   /   Packing %d   /   Batch size %d', ...
                command(arm,2),command(arm,3),countBatch),13,muted,0);
            note='Single plan. No deferred slots.';
            if slots,note='Both proposals gave the same assignment.';end
            tone=muted;
        else
            badge={'A','B'};titles={'A   /   Immediate','B   /   With slots'};
            for z=1:2
                xp=966+(z-1)*173;
                base=slab;shade=muted;
                if z==choice,base='DCF4EF';shade=sea;end
                box(xp,516,161,48,base);
                label(xp+12,530,titles{z},13,shade,1);
                label(xp+12,551,sprintf('Order %03d',log(4+z)),16,shade,1);
            end
            note=sprintf('AMR %d   /   Plan %s selected   /   Batch size %d',arm,badge{choice},countBatch);
            tone=sea;
            if log(1)==2
                if switched(pair),action='Changed to A';tone=gold;
                else,action='Kept B';end
                note=sprintf('AMR %d   /   %s   /   %d steps',arm,action,b.U(end-6,pair));
            end
        end
        label(966,581,note,14,tone,1);
        % Reconstruct four cost multipliers from the pre-dispatch state.
        % The slot price is inactive while orders are still being released.
        keys={'Return bid','Slot price','Queue wt.','ETA overlap'};
        idx=[1 4 7 8];
        if v30,idx=[4 5 7 8];end
        values=arrayfun(@(v) sprintf('%.3f',v),weights(idx),'UniformOutput',false);
        if ~slots,values{2}='off';end
        if strcmp(titleB,'NoETA29'),values{4}='off';end
        if v31
            keys(5:8)={'Peak / tick','Gate','Raw pressure','Used pressure'};
            values(5:8)={sprintf('%d',signal.peak),sprintf('%.3f',signal.gate),...
                         sprintf('%.3f',signal.raw),sprintf('%.3f',inputs(3))};
            if isfield(c,'net33')
                keys{6}='Route level';values{6}=sprintf('%d / 8',signal.level);
            end
        elseif v30
            keys(5:6)={'Pressure','Arrival burst'};
            values(5:6)={sprintf('%.3f',inputs(3)),sprintf('%.3f',inputs(4))};
            if any(strcmp(titleB,{'Constant30','Frozen30','NoTraffic30'})),values{5}='off';end
            if any(strcmp(titleB,{'Constant30','Frozen30','NoDemand30'})),values{6}='off';end
        end
        for z=1:numel(keys)
            xp=966+173*mod(z-1,2);yp=603+22*floor((z-1)/2);
            if v31
                yp=600+17*floor((z-1)/2);
                tone=ink;if z==8,tone=sea;end
                label(xp,yp,keys{z},13,muted,0);
                label(xp+161,yp,values{z},14,tone,1,'end');
            else
                label(xp,yp,keys{z},14,muted,0);
                label(xp+161,yp,values{z},16,ink,1,'end');
            end
        end
    end
else
    caption='Last compared batch';
    if onPair, caption='Current batch'; end
    label(966,501,caption,18,ink,1);
    if isempty(pair)
        label(966,563,'No competing assignments yet.',16,muted,0);
        first=find(flag>0,1);
        if ~isempty(first)
            label(966,595,sprintf('The first plans differ at T %d.',first-1),14,muted,0);
        else
            label(966,595,'No plan differs during this episode.',14,muted,0);
        end
    else
        label(1300,501,sprintf('AMR %d   /   T %d',arm,pair-1),14,sea,1,'end');
        badge={'A','B'};
        for z=1:2
            xp=966+(z-1)*173;
            base=slab; shade=muted;
            if z==choice, base='DCF4EF'; shade=sea; end
            box(xp,519,161,59,base);
            caption=['Plan ' badge{z}];
            if z==choice, caption=[caption '   /   chosen']; end
            label(xp+12,536,caption,13,shade,1);
            label(xp+12,560,sprintf('Order %03d',log(4+z)),18,shade,1);
        end
        % Score and spread describe the proposal. The chosen badge and the
        % timeline are always taken from the plant's recorded action flag.
        model='H26';
        if learned, model='V27'; end
        if v28,model='V28';end
        if shadow || strcmp(titleB,'Value'),model='H26 shadow';end
        if v28 && ~inWindow
            label(966,599,'Outside the review window',15,ink,1);
            label(966,621,'From T 112 after release, 16 or fewer pending.',13,muted,0);
        else
            label(966,597,[model '   /   est. B - A'],13,muted,0);
            label(1180,597,'Model spread',13,muted,0);
            label(966,620,sprintf('%+.3f',log(2)),18,ink,1);
            label(1180,620,sprintf('%.3f',log(3)),18,ink,1);
        end
        tone=muted;
        if log(1)==2
            if switched(pair)
                note=sprintf('Review changed plan %s to %s',badge{3-choice},badge{choice});
                tone=gold;
            else
                note=['Review kept plan ' badge{choice}];
            end
            note=sprintf('%s   /   %d steps',note,b.U(end-6,pair));
        elseif v28 && ~inWindow, note='Flow default B before verification opens';
        elseif strcmp(titleB,'Fixed28'),note='No fixed review here. Flow kept B.';
        elseif strcmp(titleB,'Verify28'),note='No model review here. Flow kept B.';
        elseif strcmp(titleB,'Rule'), note='Rule always selects A';
        elseif any(strcmp(titleB,{'Flow','FlowReview'})), note='Flow selects B without a review';
        elseif strcmp(titleB,'Value'), note='Value uses the uncorrected mean';
        else, note=sprintf('%s score selected plan %s for this batch',model,badge{choice});end
        label(966,647,note,14,tone,0);
    end
end
curve([966 1300],[662 662],1,grid);
counter=sprintf('Reviews  %d',reviewed);
if fixedReview || any(strcmp(titleB,{'Fixed28','Verify28','Review','FlowReview','Guard27'}))
    counter=[counter ' / 2'];
end
label(966,678,counter,14,sea,1);
if priced && ~fixedReview
    label(1300,678,sprintf('Batches  %d',nnz(dispatch(1:ib))),13,muted,0,'end');
else
    label(1300,678,sprintf('Changes  %d',sum(switched(1:ib))),13,muted,0,'end');
end
label(966,700,sprintf('Branch steps  %d',branchSteps),14,ink,1);
if priced
    label(1300,700,sprintf('Distinct pairs  %d',nnz(flag(1:ib)>0)),13,muted,0,'end');
else
    label(1300,700,sprintf('B used  %d / %d',sum(picked(1:ib) & flag(1:ib)>0),...
        sum(flag(1:ib)>0)),13,muted,0,'end');
end

% A common horizontal time base, including the two known disturbance windows.
box(24,730,1296,100,navy);
label(48,753,[titleB '   /   decisions'],16,snow,1);
if priced
    box(268,748,10,10,'7395AE');label(286,753,'Single plan',13,snow,0);
end
box(392,748,10,10,light); label(410,753,'Used A',13,snow,0);
box(489,748,10,10,teal); label(507,753,'Used B',13,snow,0);
if ~priced || fixedReview
    box(588,748,10,10,'FFCF81'); label(606,753,'Review kept plan',13,snow,0);
    box(740,748,10,10,'FF98BF'); label(758,753,'Review changed plan',13,snow,0);
end
if c.disturb
    box(927,748,10,10,'E58959'); label(945,753,'Fault windows',13,snow,0);
end
if pulse
    box(1059,748,10,10,'CAAEFF'); label(1077,753,'Pulse T 52',13,snow,0);
end
label(1292,753,sprintf('T %d / %d',t,T),15,teal,1,'end');
at=@(p)52+1240*p/T;
box(52,780,1240,2,'668199');
if c.disturb, box(at([42 72]),798,1240*[8 40]/T,4,'E58959'); end
if priced,box(at(find(dispatch & flag==0)-1)-1.5,775,3,12,'7395AE');end
box(at(find(flag>0 & ~picked)-1)-1,774,2,14,light);
box(at(find(flag>0 & picked)-1)-1.5,770,3,22,teal);
box(at(find(flag==2 & ~switched)-1)-4,764,8,5,'FFCF81');
box(at(find(switched)-1)-4,764,8,5,'FF98BF');
if pulse,box(at(52)-3,797,6,6,'CAAEFF');end
box(at(t)-1,763,2,39,snow);
if svg
    footer='Service model   /   Top metrics cover full runs. The decision card shows one robot per batch. Branch steps count both simulated continuations.';
    if v31
        footer='Peak is the largest one-tick arrival count over 84 ticks. The gate scales raw pressure. Used pressure is the actual input for the selected order.';
        if isfield(c,'net35')
            footer=sprintf('Full run    /    Standard P99   %d vs %d s       Maximum   %d vs %d s       Delay after release   /   2 s per tick',2*b.stats.p99,2*a.stats.p99,2*b.stats.maximum,2*a.stats.maximum);
        elseif isfield(c,'net34')
            footer='The route level selects the base prices. Neural34 adjusts 12 prices at each dispatch. The square assignment also accounts for ordinary-order delay.';
        elseif isfield(c,'net33')
            footer='One neural choice per dispatch batch. Level 0 uses the Adaptive31 price table and 8 uses Fusion32. Both retain V33 route and service adjustments.';
        end
    elseif v30
        footer='Full-run metrics above. Prices follow the selected order. Pressure and arrival burst are inputs from 0 to 1. A and B are plans in the same batch.';
    elseif priced
        footer='Full-run metrics above. The card shows one robot and four price weights computed before matching. A and B mark differing plans in the same batch.';
    end
else
    footer='Click a timeline to seek. Left / right step one tick. Up / down visit proposals. Page Up / Page Down visit reviews. Top metrics cover the full runs.';
end
label(48,814,footer,13,'CBDFE9',0);
if svg, fprintf(fd,'</svg>\n'); end
    function cells(ids,swatch,fill)
        d=swatch*pitch;
        box(x0+pitch*(c.X(ids)+.5)-d/2,y0+pitch*(c.Y(ids)+.5)-d/2,d,d,fill);
    end
    function stair(history,weight,hue)
        ix=find(diff(history(:,3))>0)+1;
        u=reshape([history(ix,1) history(ix,1)].',1,[]);
        v=reshape([history(ix-1,3) history(ix,3)].',1,[]);
        curve(toX([0 u T]),toY([history(1,3) v history(end,3)]),weight,hue);
    end
    function box(bx,by,bw,bh,fill)
        if isempty(bx) || isempty(by),return;end
        xy=[bx(:)'+zeros(size(by(:)'));by(:)'+zeros(size(bx(:)'))];
        d=[bw(:)'+zeros(1,size(xy,2));bh(:)'+zeros(1,size(xy,2))];
        if svg
            fprintf(fd,'<g fill="#%s">\n',fill);
            fprintf(fd,'<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f"/>\n',[xy;d]);
            fprintf(fd,'</g>\n');
        else
            xp1=xy(1,:); xp2=xp1+d(1,:); yp1=xy(2,:); yp2=yp1+d(2,:);
            patch('Parent',ax,'XData',[xp1;xp2;xp2;xp1],'YData',[yp1;yp1;yp2;yp2], ...
                'FaceColor',rgb261(fill),'EdgeColor','none');
        end
    end
    function curve(xline,yline,lw,hue)
        if svg
            fprintf(fd,'<polyline fill="none" stroke="#%s" stroke-width="%.2f" points="',hue,lw);
            fprintf(fd,'%.2f,%.2f ',[xline;yline]);
            fprintf(fd,'"/>\n');
        else
            line('Parent',ax,'XData',xline,'YData',yline,'Color',rgb261(hue), ...
                'LineWidth',max(.5,lw*zoom*.75));
        end
    end
    function label(tx,ty,s,h,hue,bold,anchor)
        if nargin<7,anchor='start';end
        weight='normal';if bold,weight='bold';end
        if svg
            s=strrep(strrep(strrep(s,'&','&amp;'),'<','&lt;'),'>','&gt;');
            fprintf(fd,['<text x="%.2f" y="%.2f" text-anchor="%s" font-family="Arial, sans-serif" ' ...
                'font-size="%g" font-weight="%s" fill="#%s">%s</text>\n'], ...
                tx,ty+.34*h,anchor,h,weight,hue,s);
        else
            side='left';
            if strcmp(anchor,'middle'), side='center'; end
            if strcmp(anchor,'end'), side='right'; end
            text('Parent',ax,'Position',[tx ty 0],'String',s,'Color',rgb261(hue), ...
                'FontName','Arial','Interpreter','none','UserData',h, ...
                'FontUnits','pixels','FontSize',h*zoom,'FontWeight',weight, ...
                'VerticalAlignment','middle','HorizontalAlignment',side);
        end
    end
end

function changed=overrides261(r)
preferred=r.U(end-4,:)>0;
if any(strcmp(r.c.mode,{'FlowReview','Fixed28','Verify28','Fixed29','Fixed30','Fixed31','Fixed32','Fixed33','Fixed34','Fixed35'})),preferred(:)=true;end
changed=(r.U(end-5,:)==2) & (preferred~=(r.U(end-2,:)>0));
end

function status=pulse261(c)
status=isfield(c,'pulse') && logical(c.pulse);
end

function status=is31(c)
status=isfield(c,'net31') || (numel(c.mode)>=2 && strcmp(c.mode(end-1:end),'31'));
end

function [w,slots,inputs,signal]=pricesAt261(r,i,command,arm)
% Reconstruct prices from the observed state. The displayed robot may
% differ from the first robot in the matched set used for the slot log.
c=r.c;x=observe261(r.X(:,i),c);t=x(1);
phase=x(7:6+c.n);job=x(7+10*c.n:end-3);
pending=c.release<=t & job==0;
slots=all(c.release<=t) && nnz(pending)>nnz(command(:,1)>0);
inputs=[];signal=[];
if is31(c) || isfield(c,'net30')
    % Generate the two candidate plans without executing any branch. The
    % original logged decision determines which candidate is displayed.
    if strcmp(c.mode,'Fixed35'),c.mode='Neural35';end
    if strcmp(c.mode,'Fixed34'),c.mode='Neural34';end
    if strcmp(c.mode,'Fixed33'),c.mode='Neural33';end
    if strcmp(c.mode,'Fixed32'),c.mode='Fusion32';end
    if strcmp(c.mode,'Fixed31'),c.mode='Adaptive31';end
    if strcmp(c.mode,'Fixed30'),c.mode='Dynamic30';end
    [~,d]=control261(x,c);
    chosen=d.A;
    if r.U(end-2,i)>0,chosen=d.B;end
    assert(isequal(command(d.agents,1:3),chosen(:,[1 3 4])), ...
        'Reconstructed proposal disagrees with the logged dispatch.');
    row=find(d.orderIds==command(arm,1));
    assert(isscalar(row),'Missing price for the displayed order.');
    w=d.priceTable(row,:);inputs=d.inputTable(row,:);
    if is31(c)
        signal=struct('peak',d.peak,'gate',d.gate,'raw',d.rawPressure(row));
        if isfield(c,'net33'),signal.level=d.level33;end
        assert(isscalar(signal.peak) && isscalar(signal.gate) && ...
            all(isfinite([signal.peak signal.gate signal.raw inputs(3)])) && ...
            signal.gate>=0 && signal.gate<=1 && signal.peak>=0 && signal.peak<=c.J, ...
            'Invalid pressure history for the selected order.');
    end
    if r.U(end-5,i)>0
        first=find(d.orderIds==chosen(1,1));
        assert(slots && isscalar(first) && abs(r.U(end-4,i)-d.priceTable(first,5))<1e-9,...
            'Logged slot price disagrees with the first selected order.');
    end
    return
end
w=prices29(c.net29,nnz(pending),nnz(phase>0 & phase<=8),...
    nnz(phase==4 | phase==7),sum(c.rush(pending)),nnz(job),r.U(1,i));
if strcmp(c.mode,'NoBid29'),w(1:4)=[.52 .20 .11 .82];end
if r.U(end-5,i)>0
    assert(slots && abs(r.U(end-4,i)-w(4))<1e-9, ...
        'Logged opportunity price disagrees with the pre-match state.');
end
end

function val=rgb261(h)
val=sscanf(h,'%2x%2x%2x',[1 3])/255;
end
function s=num261(x,i)
if ~isfinite(x), s='n/a';
elseif i==2, s=sprintf('%.3f',x);
elseif i==4, s=sprintf('%.0f',x);
else, s=sprintf('%.2f',x); end
end
