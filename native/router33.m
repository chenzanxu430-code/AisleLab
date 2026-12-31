function c=router33(c,root)
%ROUTER33 Precompute expert prices and distance proxies before dispatch.
part=1+(c.n==128);
model=jsondecode(fileread(fullfile(root,'policy33.json')));
v=model.profiles(part,:);
assert(model.version==33 && numel(v)==63 && all(isfinite(v)) && all(v==round(v)) && all(abs(v)<=6000));
c.x33=v(1:18);c.net33=v(19:59)/1000;c.tail33=v(60:63);
c.geo33=[(mean(min(c.catalogueHome,[],2))-11)/4 ...
         (mean(min(c.catalogueQC,[],2))-11)/2 (mean(c.back(:))-38)/5];
c.radius32=min(c.fromHome,[],2);
tmp=c;tmp.mode='Priority31';p=fusion32(tmp,root);
tmp.mode='Fusion32';z=fusion32(tmp,root);
u=mod((0:size(c.table31,1)-1)',2);
for i=0:8
    r=round(z.fusion*i/8);
    h.fusion=r;
    h.coef=c.coef31+round((p.coef31-c.coef31)*r(1)/1000);
    h.urgent=c.coef31+round((p.coef31-c.coef31)*r(2)/1000);
    h.table=c.table31+round((p.table31-c.table31).*(r(1)+(r(2)-r(1))*u)/1000);
    c.head33(i+1)=h;
end
% Catalogue geometry and fixed pack travel only, without future releases.
for k=8:8:24
    [hard,sector]=min(c.toQC(:,1:k),[],2);old=c.back(sector,:);
    proxy=inf(size(old));shortest=inf(size(hard));
    for b=1:k
        leg=min(c.toQC(:,1:k)+c.toPack(1:k,b)',[],2);
        shortest=min(shortest,leg);
        proxy=min(proxy,2*(leg-hard-6)+c.back(b,:));
    end
    c.complete33{k/8}=shortest;
    c.ret33{k/8}=old+round((proxy-old)*v(17)/1000);
end
end
