function report=audit261(K,X,c,U)
%AUDIT261 Independent offline census of states, commands and belt events.
%   Columns of X and U are samples BEFORE each update. The terminal command
%   has no successor. No call to the controller, observer, plant or KPI code.
%   This checks a service model, not physical occupancy of aisle cells.
n=c.n; T=size(X,2); H=T-1; t=0:H-1;
check(T>=2 && isequal(size(X),[9+10*n+c.J T]) && ...
      isequal(size(U),[2+4*n+7 T]) && isequal(size(K),[T 11]),'log dimensions');
check(isreal(X)&&isreal(U)&&isreal(K)&&all(isfinite([X(:);U(:);K(:)])),'nonfinite logs');
check(X==round(X),'integer plant state');
check(X(:,1)==c.x0,'initial state');
check(X(1,:)==0:H,'time base');
check(ismember(U(1,:),[8 16 24]) & U(2,:)>=0 & U(2,:)==fix(U(2,:)),'admission bounds');
check(X(2:3,2:T)==U(1:2,1:H),'capacity feedback');

% Decode all trajectories as robot-by-sample matrices, not tick updates.
R=@(i) X(6+(i-1)*n+(1:n),:);
A=@(i) U(2+(i-1)*n+(1:n),:);
P=R(1); S=R(6); J=X(7+10*n:end-3,:);
check(P>=0 & P<=10 & S>=64800 & S<=648000,'phase or battery bounds');
cmd=A(1); qc=A(2); pack=A(3); pick=A(4); issued=cmd>0;
check(cmd>=0 & cmd<=c.J & cmd==fix(cmd),'job identifier');
check(qc==fix(qc) & pack==fix(pack) & qc>=issued & pack>=issued & ...
    qc<=U(1,:).*issued & pack<=U(1,:).*issued,'station admission');
check((~issued & pick==0) | (issued & (pick==1 | pick==2)),'batch choice');
check(~issued(:,T),'terminal dispatch');
check(isequal(sort(cmd(issued)),(1:c.J)'),'dispatch multiplicity');
[vehicle,col]=find(issued);
jobs=cmd(issued); at=zeros(c.J,1); at(jobs)=col-1;
check(at>=c.release,'dispatch before release');
check(~issued(:,2:2:T),'dispatch between epochs');

% Reconcile dock sensors against the pre-action samples independently.
phase=P(:,1:H); energy0=S(:,1:H);
for k=1:size(c.bms,1)
    j=c.bms(k,1)/2+1; i=c.bms(k,2); soc=c.bms(k,3);
    if j>T, continue; end
    check(P(i,j)==0||P(i,j)==10,'BMS event outside dock');
    if j<=H
        energy0(i,j)=round(648000*soc/100);
        if soc<18, phase(i,j)=10; elseif soc==100, phase(i,j)=0; end
    end
end
start=issued(:,1:H);
check(phase(start)==0,'dispatch of unavailable robot');
available=sum(c.release<=t & at>=t,1);
quota=min(min(4,available),sum(phase==0,1));
check(sum(start,1)==quota.*(mod(t,2)==0),'dispatch quota');

% Verify the capacity hysteresis at every sample, including the last command.
pressure=sum(c.release<=(0:H) & at>=(0:H),1)+sum(P>=1 & P<=8,1);
cap=X(2,:); next=X(3,:);
allow=mod(0:H,4)==0 & (0:H)>=next;
rise=allow & ((cap==8 & pressure>=26) | (cap==16 & pressure>=64));
fall=allow & ((cap==24 & pressure<42) | (cap==16 & pressure<15));
cap=cap+8*rise-8*fall;
next(rise|fall)=X(1,rise|fall)+12+8*(cap(rise|fall)==8);
check(U(1,:)==cap & U(2,:)==next,'capacity policy');

% A review label may occur only on a quoted pair, never in an open batch.
log=U(end-5:end,:); flag=log(1,:); chosen=log(4,:);
check(ismember(flag,[0 1 2]) & log(3,:)>=0 & ismember(chosen,[0 1]),'diagnostic bounds');
check(log(:,flag==0)==0,'nonzero diagnostics without comparison');
check(pick==issued.*(1+chosen),'batch label');
for j=find(flag>0)
    ids=log(5:6,j); selected=ids(1+chosen(j));
    check(all(ids>=1 & ids<=c.J & ids==fix(ids)) && ids(1)~=ids(2),'proposal IDs');
    check(j-1>=max(c.release) && all(J(ids,j)==0) && any(cmd(:,j)==selected),'proposal timing');
end
dispatched=sum(J~=0,1); batchEnd=dispatched+sum(issued,1);
allowedReview=any(strcmp(c.mode,{'Review','Guard27','FlowReview'})) & flag>0 & X(1,:)>=112 & ...
    ((dispatched>=177 & dispatched<180 & batchEnd>=180) | ...
     (dispatched>=188 & dispatched<191 & batchEnd>=191));
v28=any(strcmp(c.mode,{'Gate28','Fixed28','Verify28','Fixed29','Fixed30','Fixed31','Fixed32','Fixed33','Fixed34','Fixed35'}));
eligible=flag>0 & X(1,:)>=112 & (c.J-dispatched)<=16;
used=[0 cumsum(flag(1:H)==2)];
extra=U(end-6,:);
check(all(extra==round(extra)) && all(extra>=0 & extra<=3600) && ...
    isequal(X(end-2,:),used) && isequal(X(end-1,:),[0 cumsum(extra(1:H))]),'review ledger');
if v28
    check(chosen(flag>0 & ~eligible)==1,'pre-window flow');
    if strcmp(c.mode,'Gate28')
        check(chosen(eligible)==(log(2,eligible)>0) & flag(eligible)==1,'direct gate');
    else
        check(chosen(flag==1)==1,'unverified switch');
        if any(strcmp(c.mode,{'Fixed28','Fixed29','Fixed30','Fixed31','Fixed32','Fixed33','Fixed34','Fixed35'}))
            allowedReview=eligible & used<2;
        else
            check(eligible(flag==2) & used(flag==2)<2,'ineligible check');
            check(flag(eligible & used<2 & (c.J-dispatched)<=4)==2,'last opportunity');
            allowedReview=flag==2;
        end
    end
    check((extra>0)==(flag==2),'missing replay cost');
else
    check(extra==0,'unexpected branch cost');
end
check((flag==2)==allowedReview & nnz(flag==2)<=2,'review timing');
work=2*sum(c.J-dispatched(flag==2));
check(work<=38+26*v28,'review work');
if strcmp(c.mode,'Rule'), check(chosen==0,'rule selection');
elseif strcmp(c.mode,'Flow') || (isfield(c,'net29') && ~v28), check(chosen==(flag>0),'flow selection');
elseif strcmp(c.mode,'FlowReview'), check(chosen(flag==1)==1,'flow review selection');
elseif ~v28 && ~strcmp(c.mode,'Value')
    check(chosen(flag==1)==(log(2,flag==1)>0),'value gate');
end

% Recover the active mission and its initial distances from commands.
job=R(3); q=R(4); b=R(5); leg2=R(7); leg3=R(8); leg4=R(9); batch=R(10);
job(issued)=jobs; q(issued)=qc(issued); b(issued)=pack(issued); batch(issued)=pick(issued);
leg2(issued)=c.toQC(sub2ind(size(c.toQC),jobs,qc(issued)));
leg3(issued)=c.toPack(sub2ind(size(c.toPack),qc(issued),pack(issued)));
leg4(issued)=c.back(sub2ind(size(c.back),pack(issued),vehicle));
timer=R(2);
timer(issued)=c.fromHome(sub2ind(size(c.fromHome),jobs,vehicle));
timer=timer(:,1:H); phase(start)=1;
down=c.disturb & t>=72 & t<112;
% Service ownership lasts through the final working interval. A paused
% robot retains its station. Lowest robot index wins simultaneous arrivals.
for bank=1:2
    queue=1+3*bank; service=queue+1;
    if bank==1, slot=q; duration=8; else, slot=b; duration=11; end
    for j=find(any(phase==queue | phase==service,1))
        owned=slot(phase(:,j)==service,j);
        check(numel(unique(owned))==numel(owned),'double booked station');
        waiting=find(phase(:,j)==queue);
        if isempty(waiting), continue; end
        blocked=false(24,1); blocked(owned)=true;
        if bank==2 && down(j), blocked(1:6)=true; end
        for i=waiting(:).'
            g=slot(i,j);
            if ~blocked(g)
                blocked(g)=true; phase(i,j)=service; timer(i,j)=duration;
            end
        end
    end
end
pause=(phase==3 & c.disturb & t>=42 & t<50) | (phase==8 & b(:,1:H)<=6 & down);
waiting=pause | phase==4 | phase==7;
working=phase>0 & phase<10 & ~waiting;
check(timer(working)>0,'nonpositive service duration');
timer=timer-working; done=working & timer==0;
newPhase=phase+done;
for k=[2 3 6 9]
    mask=done & newPhase==k;
    if k==2, timer(mask)=4;
    elseif k==3, timer(mask)=leg2(mask);
    elseif k==6, timer(mask)=leg3(mask);
    else, timer(mask)=leg4(mask);
    end
end

% Integrate positive and negative mechanical work over the same 20
% midpoint intervals. This deliberately does not read the drive LUT.
tau=(1:2:39)/20;
v=(1.4/1.3)*min(1,min(tau,2-tau)/.7);
f=(1.4/1.3/.7)*(double(tau<.7)-double(tau>1.3))+.02*9.81;
dW=f.*v/10;
perKg=sum(dW(dW>=0))/.84+.42*sum(dW(dW<0));
draw=64*double(phase>=1 & phase<=9);
empty=phase==1 | phase==9; loaded=(phase==3 | phase==6) & ~pause;
draw(empty)=round(64+205*perKg);
draw(loaded)=round(64+(205+c.kg(job(loaded)))*perKg);
expectedSOC=min(648000,energy0-draw+2160*(phase==10));
check(S(:,2:end)==expectedSOC,'per-vehicle energy or dock charging');
returned=done & phase==9;
newPhase(returned)=10*(expectedSOC(returned)<.18*648000);
newPhase(phase==10 & expectedSOC==648000)=0;
check(P(:,2:end)==newPhase,'phase transition or outage');
loggedTimer=R(2);
check(loggedTimer(:,2:end)==timer,'route or service clock');
fields={job q b leg2 leg3 leg4 batch}; columns=[3 4 5 7 8 9 10];
for k=1:numel(fields)
    next=fields{k}(:,1:H); next(returned)=0;
    logged=R(columns(k));
    check(logged(:,2:end)==next,'mission identity or route length');
end

% Only completed packing schedules a belt exit. Pending scheduled exits
% count as in transit until the eight full belt intervals have elapsed.
packed=done & phase==8;
check(nnz(packed)==c.J && isequal(sort(job(packed)),(1:c.J)'),'packing multiplicity');
[~,pcol]=find(packed); exit=zeros(c.J,1); exit(job(packed))=pcol+8;
check(exit<=H & exit>at,'missing belt exit');
time=0:H; planned=(exit-8)<=time;
ledger=-(time>at & ~planned)+exit.*planned;
check(J==ledger,'job ledger or belt duration');
complete=exit<=time;
last=max(exit.*complete,[],1);
check(X(6,:)==last,'last shipment');
check(~any(P(:,end)>0 & P(:,end)<10),'incomplete return');
active=P>0 & P<10;
check(~any(all(complete(:,1:H),1) & ~any(active(:,1:H),1)),'extra terminal ticks');

% Count the highest station that must stay powered while capacity drains.
pairs=max([U(1,1:H); q(:,1:H).*(phase>=1 & phase<=5); b(:,1:H).*(phase>=1 & phase<=8)],[],1);
facility=72*pairs+320*sum(phase==5,1)+720*sum(phase==8 & ~pause,1)+140*sum(J(:,1:H)>t,1);
traction=[0 cumsum(sum(draw,1))]; fixed=[0 cumsum(facility)];
waits=[0 cumsum(sum(waiting,1))];
check(X(4,:)==traction & X(end,:)==fixed & X(5,:)==waits,'cumulative energy or waits');
wh=(traction/.9+fixed)/3600;
expected=[time;sum(c.release<=time & at>=time,1);sum(complete,1);X(2,:);...
    sum(active,1);sum(P==5,1);sum(P==8,1);min(S,[],1)/6480;wh;waits;last].';
check(abs(K-expected)<1e-8,'indicator mismatch or future completion');
report=struct('jobs',c.J,'samples',T,'wh',wh(end),'whPerOrder',wh(end)/c.J, ...
    'finish',max(exit),'minSOC',min(S(:))/6480,'waitTicks',waits(end), ...
    'vehicleJ',traction(end),'facilityJ',fixed(end),'pausedTicks',nnz(pause), ...
    'reviews',nnz(flag==2),'reviewWork',work);
end

function check(ok,reason)
if ~all(ok(:)), error('Aisle261:Audit','Trace validation failed: %s.',reason); end
end
