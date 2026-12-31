function c=fusion32(c,root)
%FUSION32 Combine two frozen *output* price tables, never hidden units.
% Both tables and all residuals are quantized to 1/1000 before dispatch.
part=1+(c.n==128);
p=jsondecode(fileread(fullfile(fileparts(root),'extension','priority.json')));
v=p.weights(part,:)';assert(numel(v)==72 && all(isfinite(v)));
[a,b,d,e]=ndgrid(0:1,0:8,0:8,0:8);
t=prices30(v(1:66),[a(:) b(:)/8 d(:)/8 e(:)/8],'Dynamic30');
w=round(1000*v(67:72));
if strcmp(c.mode,'Priority31')
    c.net31=v;c.net30=v(1:66);c.coef31=w;c.table31=t;return
end
model=jsondecode(fileread(fullfile(root,'fusion32.json')));
r=model.profiles(part,:);
assert(model.version==32 && numel(r)==24 && all(isfinite(r)) && ...
    all(r==round(r)) && all(abs(r)<=4000) && all(r(1:2)>=0 & r(1:2)<=1000));
if strcmp(c.mode,'NoMix32'),r(1:2)=0;end
if any(strcmp(c.mode,{'NoRoute32','Blend32'})),r([3:9 17:22])=0;end
if any(strcmp(c.mode,{'NoRush32','Blend32'})),r([10:16 23:24])=0;end
c.radius32=min(c.fromHome,[],2);
c.fusion=r;c.urgentCoef=c.coef31+round((w-c.coef31)*r(2)/1000);
c.coef31=c.coef31+round((w-c.coef31)*r(1)/1000);
k=r(1)+(r(2)-r(1))*a(:);
c.table31=c.table31+round((t-c.table31).*k/1000);
end
