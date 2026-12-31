function c=scene28(n,seed,layout)
%SCENE28 Geometry and demand for the service simulator.
% Layouts 1, 2 and 3 use the same docks, stations and pickup catalogue.
% Seeds 612001..612032 , 712001..712096 , 812001..812137 , 912001..912299, V32 and V33 retail windows replay derived UCI Online Retail transaction lines.
% All other seeds use the legacy release schedule and deterministic shuffle.
if nargin<3,layout=1;end
assert(isscalar(layout) && any(layout==[1 2 3 4 5 6 7 8]),'Layout must be 1, 2, 3, 4, 5, 6, 7 or 8.');
assert(isscalar(n) && any(n==[16 32 64 128]));
assert(isscalar(seed) && seed==fix(seed) && seed>=1 && seed<=1e6);
root=fileparts(mfilename('fullpath'));
a=jsondecode(fileread(fullfile(root,'layout.json')));
if layout==8
    % New staggered transverse extension, swapped stations on both flanks.
    a.W=58;v=jsondecode(fileread(fullfile(root,'variants28.json')));
    xmap=@(u) mod(u,42)+16*(mod(u,42)>=21)+58*floor(u/42);
    a.homes=xmap(circshift(a.homes(:),17));
    q=a.q;a.q=xmap(circshift(a.b(:),-9));a.b=xmap(circshift(q(:),5));
    a.jobs(:,2)=xmap(a.jobs(:,2));a.walls=xmap(v.transverse(:));
    ylist=[5 9 12 15 18 21 24 28];
    for u=1:8
        a.walls=[a.walls;(21:31)'+5*mod(u-1,2)+58*ylist(u)];
    end
elseif layout==7
    % Held-out mixed warehouse, alternating long banks and split cross aisles.
    a.W=54;v=jsondecode(fileread(fullfile(root,'variants28.json')));
    xmap=@(u) mod(u,42)+12*(mod(u,42)>=21)+54*floor(u/42);
    a.homes=xmap(circshift(a.homes(:),-39));
    q=a.q;a.q=xmap(circshift(a.b(:),4));a.b=xmap(circshift(q(:),-8));
    a.jobs(:,2)=xmap(a.jobs(:,2));a.walls=xmap(v.longitudinal(:));
    for x=[22 30]
        rows=setdiff(5:28,[10 11 20 21]+2*(x==22));
        a.walls=[a.walls;x+54*rows(:);x+1+54*rows(:)];
    end
    for y=[7 14 19 26]
        a.walls=[a.walls;(25:28)'+54*y];
    end
elseif layout==6
    % New longitudinal layout, two central banks with staggered cross aisles.
    a.W=50;v=jsondecode(fileread(fullfile(root,'variants28.json')));
    xmap=@(u) mod(u,42)+8*(mod(u,42)>=21)+50*floor(u/42);
    a.homes=xmap(circshift(a.homes(:),27));
    a.q=xmap(circshift(a.q(:),-6));a.b=xmap(circshift(a.b(:),7));
    a.jobs(:,2)=xmap(a.jobs(:,2));a.walls=xmap(v.longitudinal(:));
    for x=[22 26]
        rows=setdiff(5:28,[9 10 21 22]+3*(x==26));
        a.walls=[a.walls;x+50*rows(:);x+1+50*rows(:)];
    end
elseif layout==5
    % Unseen cross-aisle test. Extend the central portion of every shelf row.
    a.W=50;v=jsondecode(fileread(fullfile(root,'variants28.json')));
    xmap=@(u) mod(u,42)+8*(mod(u,42)>=21)+50*floor(u/42);
    a.homes=xmap(circshift(a.homes(:),-11));
    a.q=xmap(circshift(a.q(:),3));a.b=xmap(circshift(a.b(:),-5));
    a.jobs(:,2)=xmap(a.jobs(:,2));a.walls=xmap(v.transverse(:));
    for y=unique(floor(v.transverse(:)/42))'
        a.walls=[a.walls;(21:28)'+50*y];
    end
elseif layout==4
    % Widen the footprint, insert three shelf banks, reindex home docks and
    % exchange QC/packing bays. The shelf gaps alternate service corridors.
    xmap=@(v) mod(v,42)+12*(mod(v,42)>=21)+54*floor(v/42);
    a.W=54;a.homes=xmap(circshift(a.homes(:),19));
    q=a.q;a.q=xmap(a.b);a.b=xmap(q);
    a.walls=xmap(a.walls(:));a.jobs(:,2)=xmap(a.jobs(:,2));
    for x=[22 26 30]
        rows=setdiff(5:28,13+4*(x==26)+(0:1));
        a.walls=[a.walls;x+54*rows(:);x+1+54*rows(:)];
    end
elseif layout~=1
    variants=jsondecode(fileread(fullfile(root,'variants28.json')));
    if layout==2,a.walls=variants.longitudinal;else,a.walls=variants.transverse;end
end
c.layout=layout;more=seed>=712001 && seed<=712096;
held=seed>=812001 && seed<=812137;
new31=seed>=912001 && seed<=912299;
new32=seed>=932001 && seed<=933060;
new33=seed>=962001 && seed<=963817;
new34=seed>=972001 && seed<=974958;
c.retail=new34 || new33 || new32 || new31 || (seed>=612001 && seed<=612032) || more || held;
c.W=a.W;c.H=a.H;c.walls=a.walls(:)+1;c.home=a.homes(1:n)+1;c.home=c.home(:);
c.q=a.q(:)+1;c.b=a.b(:)+1;c.J=size(a.jobs,1);assert(c.J==192);
if c.retail
    if new34
        f=fullfile(fileparts(root),'data','holdout35.csv');rows=(seed-972001)*c.J;
    elseif new33
        f=fullfile(fileparts(root),'data','holdout33.csv');rows=(seed-962001)*c.J;
    elseif new32
        f=fullfile(fileparts(root),'data','holdout32.csv');rows=(seed-932001)*c.J;
    elseif new31
        f=fullfile(fileparts(root),'data','holdout31.csv');rows=(seed-912001)*c.J;
    elseif held
        f=fullfile(fileparts(root),'data','holdout30.csv');rows=(seed-812001)*c.J;
    elseif more
        f=fullfile(fileparts(root),'data','holdout29.csv');rows=(seed-712001)*c.J;
    else
        f=fullfile(fileparts(root),'data','retail-orders.csv');rows=(seed-612001)*c.J;
    end
    if new33 || new34
        % Read the contiguous numeric windows once. Refresh on file change.
        persistent db stamp
        fi=dir(f);this={f,fi.bytes,fi.datenum};
        if isempty(db) || ~isequal(stamp,this)
            db=dlmread(f,',',1,0);stamp=this;
        end
        assert(rows+c.J<=size(db,1),'Window not found.');
        t=db(rows+(1:c.J),:);
    else
        t=dlmread(f,',',[rows+1 0 rows+c.J 8]);
    end
    assert(isequal(size(t),[c.J 9]) && all(t(:,1)==seed & t(:,2)==seed-612000-100000*double(more)-200000*double(held)-300000*double(new31)-320000*double(new32)-350000*double(new33)-360000*double(new34)));
    assert(isequal(t(:,3),(1:c.J)') && all(t(:,5)==floor((t(:,4)+45)/90)));
    assert(all(t(:,8)==10+min(80,2*t(:,7))) && all(t(:,9)==0 | t(:,9)==1));
    slots=unique(a.jobs(:,2)+1);
    if layout==8,slots=slots(1+mod(41*(0:72)'+5,73));end
    if layout==7,slots=slots(1+mod(23*(0:72)'+43,73));end
    if layout==6,slots=slots(1+mod(19*(0:72)'+37,73));end
    if layout==5,slots=slots(1+mod(17*(0:72)'+29,73));end
    if layout==4,slots=slots(1+mod(31*(0:72)'+17,73));end
    c.pick=slots(1+mod(t(:,6),numel(slots)));
    c.release=t(:,5);c.kg=t(:,8);c.rush=t(:,9);
else
    idx=(1:c.J)';state=seed;
    if seed>1
        for i=c.J:-1:2
            state=mod(48271*state,2147483647);
            j=1+mod(state,i);idx([i j])=idx([j i]);
        end
    end
    c.release=a.jobs(:,1);c.pick=a.jobs(idx,2)+1;
    c.rush=a.jobs(idx,3);c.kg=a.jobs(idx,4);
end
assert(all(diff(c.release)>=0) && all(c.kg>=0 & c.kg<=90));
c.X=mod((0:a.W*a.H-1)',a.W);c.Y=floor((0:a.W*a.H-1)'/a.W);
% Cache only the geometry-dependent distance table. Never cache orders,
% actions or queues. Replacing a layout invalidates its entry on the next call.
persistent cache
if isempty(cache),cache=cell(8,1);end
geometry=[a.W;a.H;a.homes(:);a.q(:);a.b(:);a.walls(:)];
if isempty(cache{layout}) || ~isequal(cache{layout}.key,geometry)
    cache{layout}=struct('key',geometry,'D',distances(a,c));
end
D=cache{layout}.D;
h=numel(a.homes);
catalogue=unique(a.jobs(:,2)+1);
c.catalogueHome=D(catalogue,1:n);c.catalogueQC=D(catalogue,h+(1:24));
c.fromHome=D(c.pick,1:n);c.toQC=D(c.pick,h+(1:24));
c.toPack=D(c.q,h+24+(1:24));c.back=D(c.b,1:n);
assert(all(c.fromHome(:)>0)&&all(c.toQC(:)>0)&&all(c.toPack(:)>0)&&all(c.back(:)>0));
end

function D=distances(a,c)
% Wavefront distances allow a private station only as an endpoint.
homes=a.homes(:)+1;
ok=c.X>0 & c.X<c.W-1 & c.Y>0 & c.Y<c.H-1;
ok([c.walls;homes])=false;
u=find(ok);v=repmat(u,4,1);z=[u-1;u+1;u-a.W;u+a.W];
edges=ok(z);adj=sparse(v(edges),z(edges),1,numel(ok),numel(ok));
targets=[homes;c.q;c.b];
door=[homes+sign(16-c.Y(homes))*a.W;c.q+sign(20-c.X(c.q));c.b+sign(20-c.X(c.b))];
assert(all(ok(door)) && all(ok(a.jobs(:,2)+1)));
D=zeros(numel(ok),numel(targets));D(sub2ind(size(D),door,(1:numel(door))'))=1;
wave=D;
for k=2:numel(ok)
    wave=(adj*wave>0)&D==0;
    if ~any(wave(:)),break;end
    D(wave)=k;
end
assert(all(D(ok,1)>0),'Disconnected aisle.');
D(targets,:)=D(door,:)+1;
end

