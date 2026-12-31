function c=config261(n,seed,mode,disturb,bms,layout)
%CONFIG261 Native service model. The two-second clock is in ticks internally.
if nargin<1, n=32; end
if nargin<2, seed=1; end
if nargin<3, mode='Joint'; end
if nargin<4, disturb=true; end
if nargin<5, bms=zeros(0,3); end
if nargin<6, layout=1; end
assert(isscalar(n) && ismember(n,[16 32 64 128]));
assert(isscalar(seed) && isfinite(seed) && seed==fix(seed) && seed>=1 && seed<=1e6);
assert(isscalar(disturb) && ismember(disturb,[0 1]));
mode=char(mode);
assert(any(strcmp(mode,{'Rule','Flow','Value','Joint','Review','Uncoupled','Learn27','Guard27','FlowReview','Gate28','Fixed28','Verify28','Direct29','Fixed29','NoETA29','NoBid29','Static29','Fit29','Constant30','Dynamic30','Fixed30','NoTraffic30','NoDemand30','Frozen30','Adaptive31','Fixed31','Raw31','Blind31','NoWave31','NoTail31','Priority31','Fusion32','Fixed32','NoMix32','NoRoute32','NoRush32','Blend32','Radius32','Neural33','Fixed33','NoGate33','NoLive33','NoGeo33','Hard33','Neural34','Fixed34','Hard34','NoTail34','NoLive34','NoGeo34','NoPrice34','Neural35','Fixed35','Bias35','Static35','NoTail35','NoPrice35','Hard35'})),'Unknown policy');
root=fileparts(mfilename('fullpath'));
c=scene28(n,seed,layout);
c.n=n;c.seed=seed;c.mode=mode;c.disturb=logical(disturb);
c.weights=jsondecode(fileread(fullfile(root,'value261.json')));
if any(strcmp(mode,{'Learn27','Guard27'}))
    assert(n==32 || n==128,'V27 has been trained for 32 and 128 robots only.');
    w=jsondecode(fileread(fullfile(root,'value27.json')));
    assert(w.version==27 && w.first==401 && w.last==464);
    c.head27=w.group(1+(n==128));
    assert(c.head27.fleet==n);
end
if any(strcmp(mode,{'Gate28','Fixed28','Verify28'}))
    assert(n==32 || n==128,'V28 supports trained fleets of 32 and 128 robots.');
    w=jsondecode(fileread(fullfile(root,'value28.json')));
    assert(w.version==28 && w.lastFit==9048 && w.lastTune==9064);
    c.head28=w.head(1+(n==128));assert(c.head28.n==n);
end
if any(strcmp(mode,{'Direct29','Fixed29','NoETA29','NoBid29','Static29','Fit29','Constant30','Dynamic30','Fixed30','NoTraffic30','NoDemand30','Frozen30','Adaptive31','Fixed31','Raw31','Blind31','NoWave31','NoTail31','Priority31','Fusion32','Fixed32','NoMix32','NoRoute32','NoRush32','Blend32','Radius32','Neural33','Fixed33','NoGate33','NoLive33','NoGeo33','Hard33','Neural34','Fixed34','Hard34','NoTail34','NoLive34','NoGeo34','NoPrice34','Neural35','Fixed35','Bias35','Static35','NoTail35','NoPrice35','Hard35'}))
    assert(n==32 || n==128);
    c.net29=zeros(95,1);
    if any(strcmp(mode,{'Constant30','Dynamic30','Fixed30','NoTraffic30','NoDemand30','Frozen30','Adaptive31','Fixed31','Raw31','Blind31','NoWave31','NoTail31','Priority31','Fusion32','Fixed32','NoMix32','NoRoute32','NoRush32','Blend32','Radius32','Neural33','Fixed33','NoGate33','NoLive33','NoGeo33','Hard33','Neural34','Fixed34','Hard34','NoTail34','NoLive34','NoGeo34','NoPrice34','Neural35','Fixed35','Bias35','Static35','NoTail35','NoPrice35','Hard35'}))
        if any(strcmp(mode,{'Adaptive31','Fixed31','Raw31','Blind31','NoWave31','NoTail31','Priority31','Fusion32','Fixed32','NoMix32','NoRoute32','NoRush32','Blend32','Radius32','Neural33','Fixed33','NoGate33','NoLive33','NoGeo33','Hard33','Neural34','Fixed34','Hard34','NoTail34','NoLive34','NoGeo34','NoPrice34','Neural35','Fixed35','Bias35','Static35','NoTail35','NoPrice35','Hard35'}))
            model=jsondecode(fileread(fullfile(root,'policy31.json')));
            assert(model.version==31);
            c.net31=model.weights(1+(n==128),:)';
            assert(numel(c.net31)==72 && all(isfinite(c.net31)));
            c.coef31=round(1000*c.net31(67:72));
            c.net30=c.net31(1:66);
            % All 1,458 rounded feature combinations, once per episode.
            [a,b,d,e]=ndgrid(0:1,0:8,0:8,0:8);
            c.table31=prices30(c.net30,[a(:) b(:)/8 d(:)/8 e(:)/8],'Dynamic30');
            if endsWith(mode,'33') || endsWith(mode,'34') || endsWith(mode,'35')
                c=router33(c,root);
                if endsWith(mode,'35')
                    policy=jsondecode(fileread(fullfile(root,'policy35.json')));
                    theta=policy.profiles(1+(n==128),:);
                    assert(policy.version==35 && numel(theta)==128 && all(theta==round(theta)) && all(abs(theta)<=6000));
                    if strcmp(mode,'NoTail35')
                        old=jsondecode(fileread(fullfile(root,'policy34.json')));
                        theta(1:8)=old.profiles(1+(n==128),1:8);theta(125:128)=0;
                    end
                    c.net35=theta(9:124)/1000;c.tail33=theta(1:4);
                    c.cut34=theta(5:8);c.guard35=theta(125:128);
                elseif endsWith(mode,'34')
                    model=jsondecode(fileread(fullfile(root,'policy34.json')));
                    theta=model.profiles(1+(n==128),:);
                    assert(model.version==34 && numel(theta)==104 && all(theta==round(theta)) && all(abs(theta)<=6000));
                    c.net34=theta(9:end)/1000;c.cut34=zeros(1,4);
                    if ~strcmp(mode,'NoTail34')
                        c.tail33=theta(1:4);c.cut34=theta(5:8);
                    end
                end
            elseif strcmp(mode,'Radius32')
                if n==128 || mean(min(c.catalogueHome,[],2))>=12,c=fusion32(c,root);end
            elseif strcmp(mode,'Priority31') || endsWith(mode,'32')
                c=fusion32(c,root);
            end
        else
        model=jsondecode(fileread(fullfile(root,'policy30.json')));
        assert(model.version==30);
        field='Dynamic30';if strcmp(mode,'Constant30'),field='Constant30';end
        theta=model.weights.(field);c.net30=theta(1+(n==128),:)';
        assert(isequal(size(c.net30),[66 1]) && all(isfinite(c.net30)));
        end
    elseif ~any(strcmp(mode,{'Static29','Fit29'}))
        model=jsondecode(fileread(fullfile(root,'policy29.json')));
        assert(model.version==29);
        c.net29=model.theta(:,1+(n==128));
        assert(isequal(size(c.net29),[95 1]) && all(isfinite(c.net29)));
    end
    % Q-major column vectors. Reuse the identical enumeration at all epochs.
    for count=[8 16 24]
        [q,b]=ndgrid(1:count,1:count);q=q(:);b=b(:);
        c.menu(count/8)=struct('q',q,'b',b,'leg',c.toPack(sub2ind([24 24],q,b)));
    end
end
c.nx=9+10*n+c.J;c.nu=2+4*n+7;
R=zeros(n,10);i=(0:n-1)';R(:,6)=round(648000*(.38+mod(37*i+23,59)/100));
R(mod(i,17)==5,6)=round(.144*648000);
R(R(:,6)<.18*648000,1)=10;
c.x0=[0;8;0;0;0;0;R(:);zeros(c.J,1);0;0;0];
c.lookup=drive261((0:90)');
if isempty(bms),bms=zeros(0,3);end
assert(isnumeric(bms)&&size(bms,2)==3&&all(isfinite(bms(:))));
assert(all(bms(:,1)>=0 & mod(bms(:,1),2)==0));
assert(all(bms(:,2)>=1 & bms(:,2)<=n & bms(:,2)==floor(bms(:,2))));
assert(all(bms(:,3)>=10 & bms(:,3)<=100) && size(unique(bms(:,1:2),'rows'),1)==size(bms,1));
c.bms=bms;
end
