function [K,X,c,U]=aisle261(varargin)
%AISLE261 Simulate until all orders reach the belt exit and all vehicles return.
% A second struct argument may supply the common, policy-independent prefix
% for study28. It is discarded before the first divergent proposal.
root=fileparts(mfilename('fullpath'));dir28=fullfile(root,'native');
if ~strcmp(which('config261'),fullfile(dir28,'config261.m')),addpath(dir28);end
shared=nargin==2 && isstruct(varargin{1}) && isstruct(varargin{2});
if nargin>=1 && isstruct(varargin{1}),c=varargin{1};else,c=config261(varargin{:});end
x=c.x0;limit=4000;
X=zeros(c.nx,limit+1);K=zeros(limit+1,11);U=zeros(c.nu,limit+1);
first=1;
if shared
    v=varargin{2};f=v.c;
    if strcmp(c.mode,'Fixed31')
        assert(strcmp(f.mode,'Adaptive31') && isequal(c.net31,f.net31));
    elseif strcmp(c.mode,'Fixed30')
        assert(strcmp(f.mode,'Dynamic30') && isequal(c.net30,f.net30));
    elseif strcmp(c.mode,'Fixed29')
        assert(strcmp(f.mode,'Direct29') && isequal(c.net29,f.net29));
    else
        assert(strcmp(f.mode,'Flow'));
    end
    assert(isempty(c.bms) && isempty(f.bms));
    for key={'n','seed','layout','disturb','release','pick','rush','kg','x0','walls','fromHome','toQC','toPack','back'}
        assert(isequal(f.(key{1}),c.(key{1})),'Incompatible demand, fleet or layout');
    end
    open=v.K(:,1)<max(c.release);
    if any(strcmp(c.mode,{'Gate28','Fixed28','Verify28','Fixed29','Fixed30','Fixed31'}))
        open=open | v.K(:,1)<112 | v.K(:,2)>16;
    else
        assert(any(strcmp(c.mode,{'Rule','Learn27'})));
    end
    first=find(~open,1);assert(~isempty(first));
    j=1:first-1;
    K(j,:)=v.K(j,:);U(:,j)=v.U(:,j);X(:,j)=v.X(:,j);
    x=v.X(:,first);
    clear v f varargin;
end
for i=first:limit+1
    X(:,i)=x;K(i,:)=kpi261(x,c);
    z=observe261(x,c);U(:,i)=control261(z,c);
    if K(i,3)==c.J && K(i,5)==0
        K=K(1:i,:);X=X(:,1:i);U=U(:,1:i);return
    end
    x=plant261(z,U(:,i),c);
end
error('AisleLab:Timeout','Service horizon exhausted');
end
