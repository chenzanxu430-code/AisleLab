function trial=fork28(x,ua,ub,c)
%FORK28 Two real plant continuations. Only this action differs. No future
% measurements or events may be read and no review can run recursively.
assert(x(1)>=112 && all(c.release<=x(1)));
n=c.n;J=x(7+10*n:end-3);assert(nnz(J==0)<=16 && nnz(J==0)>0);
if isfield(c,'net35'),c.mode='Neural35';elseif isfield(c,'net34'),c.mode='Neural34';elseif isfield(c,'net33'),c.mode='Neural33';elseif isfield(c,'fusion'),c.mode='Fusion32';elseif isfield(c,'net31'),c.mode='Adaptive31';elseif isfield(c,'net30'),c.mode='Dynamic30';elseif isfield(c,'net29'),c.mode='Direct29';else,c.mode='Flow';end
c.disturb=false;c.bms=zeros(0,3);
c.suffixOnly=true;
[A,i]=advance28(x,ua,c);[B,j]=advance28(x,ub,c);
admit=A.rate>=B.rate && A.wh<=B.wh && A.rush<=B.rush && ...
      A.ordinary<=B.ordinary && A.utility>B.utility+1e-8;
if isfield(c,'net35'),admit=admit && A.p99<=B.p99 && A.maximum<=B.maximum;end
trial=struct('A',A,'B',B,'takeA',admit,'steps',i+j,'delta',A.utility-B.utility);
end

function [s,j]=advance28(x,cmd,c)
n=c.n;
for j=1:1800
    x=plant261(x,cmd,c);
    J=x(7+10*n:end-3);
    if all(J>0 & J<=x(1)) && ~any(x(7:6+n)>0 & x(7:6+n)<10)
        s=summary261(x,c);return;
    end
    cmd=control261(x,c);
end
error('Aisle28:Budget','Unfinished simulation branch at its safety limit.');
end
