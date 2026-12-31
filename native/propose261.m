function [A,B,feat]=propose261(c,R,J,t,k,pending,free)
%PROPOSE261 Two feasible, equal-size plans from the same observation.
% Columns: job, vehicle, QC, pack, home-pick, pick-QC, QC-pack, return,
% queue waits Q/B, trip joules, exit, return time, Q/B workload, Q/B start.
feat=[];B=[];[agents,pool,m,p]=pool29(c,t,pending,free);
% Enumerate admissible station pairs for every present candidate.
[ia,ip]=ndgrid(1:m,1:p); veh=agents(ia(:));job=pool(ip(:));job=job(:);veh=veh(:);
f=c.fromHome(sub2ind(size(c.fromHome),job,veh));
[Q,Bay]=ndgrid(1:k,1:k);Q=Q(:);Bay=Bay(:);
loc=sub2ind([24,24],Q,Bay);
leg=c.toPack(loc)';g=c.toQC(job,Q);w=c.back(Bay,veh)';
ph=R(:,1);
qL=accumarray(R(ph>=1 & ph<=5,4),1,[24 1]);
bL=accumarray(R(ph>=1 & ph<=8,5),1,[24 1]);
% Only an ongoing outage can change the estimate. No unseen event table.
outage=double(c.disturb && t>=72 && t<112)*max(0,112-t);
wq=8*qL(Q)';wb=11*bL(Bay)'+outage*(Bay'<=6);
ship=f+g+leg+31+wq+wb;
joule=(f+w)*c.lookup(1)+(g+leg).*c.lookup(1+c.kg(job))+64*(23+wq+wb);
% A and B have identical within-edge station prices, so a difference
% in decisions can only arise from the matching objective.
[~,idx]=min((1+.75*c.rush(job)).*ship+.34*w+.11*joule/250,[],2);
rows=(1:numel(job))';pos=sub2ind(size(g),rows,idx);
q=Q(idx);b=Bay(idx);g=g(pos);w=w(pos);leg=c.toPack(loc(idx));
qs=t+f+4+g+wq(idx)';bs=qs+8+leg+wb(idx)';
ex=ship(pos)+t;back=ex-8+w;
offers=[job veh q b f g leg w wq(idx)' wb(idx)' joule(pos) ex back qL(q) bL(b) qs bs];
rank=reshape(f+.23*(g+leg+w)+.4*(wq(idx)'+wb(idx)')-52*c.rush(job)-.10*(t-c.release(job)),m,p);
a=assign261(rank);
A=offers(sub2ind([m p],(1:m)',a),:);
if any(c.release>t),return;end
% Predict each nonparticipating robot's next free instant. Retain its
% bay exactly once in the opportunity-aware version. Queue waits here
% are estimates. The plant independently enforces physical exclusivity.
eta=R(:,2);
eta=eta+(ph==1)*4+(ph>=1 & ph<=2).*R(:,7)+(ph>=1 & ph<=4)*8+...
    (ph>=1 & ph<=5).*R(:,8)+(ph>=1 & ph<=7)*11+(ph>=1 & ph<=8).*R(:,9);
charge=(ph==10);eta(charge)=ceil((648000-R(charge,6))/2160);
eta(agents)=Inf;[~,s]=sort(eta);s=s(1:min(c.n-m,16));eta=max(1,eta);
arrive=eta(s)+c.fromHome(pool,s)';
[sorted,~]=sort(arrive,1);best=sorted(1,:)';spare=min(16,sorted(2,:)'-best);
hard=min(c.toQC(pool,1:k),[],2);
age=t-c.release(pool);rush=c.rush(pool);
now=reshape((ex-t)+.24*w+.16*joule(pos)/250,m,p)-...
    (52*rush+.15*age)';
% All quoted costs are relative to now. The future rows model one slot per
% returning vehicle. Deferred jobs are never committed by the current action.
later=arrive+hard'+42+max(0,arrive+age'+hard'+42-155)*.4+...
    rush'.*max(0,arrive+age'+hard'+42-65)*.8;
if strcmp(c.mode,'Uncoupled')
    bcol=assign261(now-min(later,[],1));
else
    choice=assign261([now;later(1:p-m,:)]); bcol=choice(1:m);
end
if all(a==bcol),B=A;return;end
B=offers(sub2ind([m p],(1:m)',bcol),:);
nDone=sum(J~=0);latest=max([t;J]);
% Unobserved cell-level conflicts, turns and graph-head context use
% training means instead of fabricated measurements.
[F1,S1]=describe(A,a);[F2,S2]=describe(B,bcol);
r=F2-F1;st=S2-S1;missing=[3 6 11 12 13];
r(missing)=c.weights.route.mu(missing);
st(12)=c.weights.station.mu(12);
ctx=[t nDone numel(pending) latest-t k mean(ph>=1 & ph<=8) c.n ...
     double(nDone>=135) double(nDone>=168) c.J-nDone-m reshape(c.weights.ctx.mu(11:15),1,[])];
feat=struct('route',r,'station',st,'ctx',ctx);

function [r0,st0]=describe(X,pick)
    ids=X(:,1);urgent=logical(c.rush(ids));l=X(:,12)-c.release(ids);
    normal=l(~urgent);delay=t+best(pick)+hard(pick)+42;
    totalWait=sum(X(:,9)+X(:,10));last=max([latest;X(:,12)]);home=max(X(:,13));
    waitTail=sum(max(0,delay-c.release(ids)-155)-max(0,l-155));
    rem=t;tail=0;
    if nDone>=135
        rest=true(p,1);rest(pick)=false;
        estimated=t+best(rest)+hard(rest)+42;
        rem=max([t;estimated]); jj=pool(rest); out=J>0 & ~c.rush;
        % The other pending jobs and on-board loads are not scheduled
        % in this look-ahead. This is a local tail proxy, not an SLA.
        samples=sort([J(out)-c.release(out);normal;estimated(~rush(rest))-c.release(jj(~rush(rest)))]);
        if ~isempty(samples),tail=samples(ceil(.95*numel(samples)));end
    end
    shared=0;overlap=0;
    for ii=1:m
        for jj=1:ii-1
            eq=X(ii,3:4)==X(jj,3:4);
            shared=shared+sum(eq);
            overlap=overlap+sum(eq.*max(0,[9 12]-abs(X(ii,16:17)-X(jj,16:17))));
        end
    end
    work=sum(X(:,11))/250;traffic=sum(sum(X(:,5:8)));
    r0=[traffic totalWait 0 work sum(X(:,5)) 0 sum(best(pick)-X(:,5)) ...
        work-sum(best(pick)+hard(pick)) sum(delay-X(:,12)) sum(spare(pick)) ...
        0 0 0 sum(age(pick)) sum(urgent) sum(l(urgent)-65) max([0;delay-latest]) ...
        max([0;normal]) sum(max(0,normal-155)) sum(normal>165) waitTail last ...
        max(last,rem) home tail rem home];
    qDelay=sum(X(:,6)+X(:,9));bDelay=sum(X(:,7)+X(:,10));blocked=overlap;
    st0=[sum(X(:,14)) sum(X(:,15)) qDelay bDelay sum(X(:,8)) blocked ...
        max(X(:,14)) max(X(:,15)) shared overlap blocked*totalWait 0 ...
        overlap*(last-t) bDelay*sum(max(0,normal-155))];
end
end

