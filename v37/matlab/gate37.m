function [take,r] = gate37(A,B,lag,urgent,index,adaptive)
%GATE37 Compare completed alternatives. Positive lag means a later exit.
% Units are plant ticks. Only review three checks individual order losses.
lag=lag(:);urgent=logical(urgent(:));
assert(numel(lag)==numel(urgent) && all(isfinite(lag)));
early=sum(max(0,-lag));late=sum(max(0,lag));gain=B.finish-A.finish;
rush=max([0;lag(urgent)]);ordinary=max([0;lag(~urgent)]);
six=A.rate>=B.rate && A.wh<=B.wh && A.rush<=B.rush && ...
    A.ordinary<=B.ordinary && A.p99<=B.p99 && A.maximum<=B.maximum;
protect=true;limit=-1;
if index==3
    if adaptive
        limit=min(12,max(0,2*gain)+floor(early/8));
        protect=late<=early;
    else
        limit=5;
    end
    protect=protect && rush==0 && ordinary<=limit;
end
delta=A.utility-B.utility;
take=six && protect && delta>1e-8;
r=[six;protect;take;rush;ordinary;delta;limit;early;late;gain];
end
