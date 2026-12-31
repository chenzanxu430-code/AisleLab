function [u,detail]=control261(x,c)
detail=[];
%CONTROL261 Observe, quote and dispatch, with no mutable persistent state.
n=c.n;t=x(1);R=reshape(x(7:6+10*n),n,10);J=x(7+10*n:end-3);
pending=find(c.release<=t & J==0);free=find(R(:,1)==0);
k=x(2);next=x(3);
pressure=numel(pending)+sum(R(:,1)>0 & R(:,1)<=8);
if mod(t,4)==0 && t>=next
    if k==8 && pressure>=26,k=16;
    elseif k==16 && pressure>=64,k=24;
    elseif k==16 && pressure<15,k=8;
    elseif k==24 && pressure<42,k=16;
    end
    if k~=x(2),next=t+12+8*(k==8);end
end
u=[k;next;zeros(4*n+7,1)];
if mod(t,2)~=0||isempty(free)||isempty(pending),return;end
if isfield(c,'net31')
    if nargout>1
        [u,detail]=dispatch31(x,u,c,R,J,t,k,pending,free);
    else
        u=dispatch31(x,u,c,R,J,t,k,pending,free);
    end
    return
end
if isfield(c,'net30')
    if nargout>1
        [u,detail]=dispatch30(x,u,c,R,J,t,k,pending,free);
    else
        u=dispatch30(x,u,c,R,J,t,k,pending,free);
    end
    return
end
if isfield(c,'net29')
    if nargout>1
        [u,detail]=dispatch29(x,u,c,R,J,t,k,pending,free);
    else
        u=dispatch29(x,u,c,R,J,t,k,pending,free);
    end
    return
end
[A,B,f]=propose261(c,R,J,t,k,pending,free);
u=put(u,A,n,1);
if isempty(f),return;end
if isfield(c,'suffixOnly') && c.suffixOnly
    % The internal Flow reference always takes B, and has no downstream
    % consumers of scores. Keep the physical assignment unchanged.
    assert(strcmp(c.mode,'Flow'));u=put(u,B,n,2);return
end
flag=1;d=sum(J~=0);m=size(A,1);
v28=any(strcmp(c.mode,{'Gate28','Fixed28','Verify28'}));
if v28 && t>=112 && c.J-d<=16
    [score,sd,priority,hits]=value28(describe27(f,A,B),c.head28);
    select=true;trial=[];
    if strcmp(c.mode,'Gate28')
        select=score>0;
    elseif x(end-2)<2 && (strcmp(c.mode,'Fixed28') || ...
            priority>=c.head28.threshold || c.J-d<=4)
        flag=2;trial=fork28(x,u,put(u,B,n,2),c);
        select=~trial.takeA;u(end-6)=trial.steps;
    end
    if nargout>1
        detail=struct('priority',priority,'acceptEstimate',hits,'trial',trial, ...
            'A',A(:,1:4),'B',B(:,1:4),'pending',c.J-d,'tick',t,'score',score,'spread',sd);
    end
elseif strcmp(c.mode,'Learn27') || strcmp(c.mode,'Guard27')
    [score,sd]=value27(describe27(f,A,B),c.head27);select=score>0;
else
    [score,parts,sd]=value261(f.route,f.station,f.ctx,c.weights);
    select=score>0;
    if strcmp(c.mode,'Rule')
        select=false;
    elseif v28 || strcmp(c.mode,'Flow') || strcmp(c.mode,'FlowReview')
        select=true;
    elseif strcmp(c.mode,'Value')
        select=parts(1)>0;
    end
end
if t>=112 && (strcmp(c.mode,'Review') || strcmp(c.mode,'Guard27') || strcmp(c.mode,'FlowReview')) && ...
        ((d<180 && d+m>=180) || (d<191 && d+m>=191))
    % Each cut can be crossed at most once, since we commit the entire
    % batch. The extra gate limits work to 2*((192-177)+(192-188))=38.
    if (d<180 && d>=177) || d>=188
        flag=2; a=roll(x,u,c); b=roll(x,put(u,B,n,2),c);
        if a~=b,select=b>a;end
    end
end
if select,u=put(u,B,n,2);end
diffRow=find(A(:,1)~=B(:,1),1);
u(end-5:end)=[flag;score;sd;double(select);A(diffRow,1);B(diffRow,1)];
end
function u=put(u,M,n,which)
Y=zeros(n,4);Y(M(:,2),:)=[M(:,[1,3,4]) repmat(which,size(M,1),1)];
u(3:2+4*n)=Y(:);
end
function objective=roll(x,u,c)
% Blind to all unobserved BMS inputs. The two scheduled disruptions
% have elapsed before reviews are permitted. No recursing on the suffix.
c.mode='Rule';c.bms=zeros(0,3);c.disturb=false;
x=plant261(x,u,c);
for j=1:1200
    if all(x(7+10*c.n:end-3)>0 & x(7+10*c.n:end-3)<=x(1)) && ...
            ~any(x(7:6+c.n)>0 & x(7:6+c.n)<10)
        stats=summary261(x,c);objective=stats.utility;return
    end
    x=plant261(x,control261(x,c),c);
end
error('AisleLab:ReviewTimeout','Counterfactual suffix exhausted its time budget.');
end
