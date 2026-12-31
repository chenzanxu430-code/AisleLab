function extremes39(output)
%EXTREMES39 Inspect the maximum paired delays after the evaluation is frozen.
% Use a new output filename to keep the archive intact.
assert(~isfile(output),'Choose an unused file.');
here=fileparts(mfilename('fullpath'));
addpath(fullfile(fileparts(fileparts(here)),'demo'));
jobs=[974125 0 111;974125 0 136;974833 1 132;972788 1 38;972128 1 157];
policies={'Carry36','Main37','Main38','Fixed38','NoPool39','NoMatch39','Fixed39','NoRoute39','Main39'};
f=fopen(output,'wt');assert(f>0);cleanup=onCleanup(@()fclose(f)); %#ok<NASGU>
fprintf(f,'seed,layout,pulse,order,method,release,urgent,robot,assigned,pickup,qc,admitQC,pack,admitPack,belt,exit,opportunities,inPool,shortMatch,firstInPool,firstShortMatch,firstCredit,ordinaryMaxWait,lastExit\n');
for seed=unique(jobs(:,1))'
    selected=jobs(jobs(:,1)==seed,:);
    p=selected(1,2);
    for k=1:numel(policies)
        name=policies{k};
        r=case39(128,seed,8,logical(p),name);
        a=trace35(r); ordinary=a.jobs(~[a.jobs.urgent]);
        maxWait=max([ordinary.tick]-[ordinary.release]);
        for j=selected(:,3)'
            h=a.jobs(j);z=probe39(r,j);
            pool=z(z(:,10)>0,1);short=z(z(:,11)>0,1);
            credit=z(z(:,6)>0 & z(:,3)>z(:,18),1);
            if k<5,credit=[];end
            pool(end+1)=-1;short(end+1)=-1;credit(end+1)=-1;
            order=[h.release h.urgent h.robot h.tick h.arrivePick h.arriveQC h.startQC h.arrivePack h.startPack h.startBelt h.delivered];
            fprintf(f,'%d,8,%d,%d,%s',seed,p,j,name);
            fprintf(f,',%d',[order sum(z(:,[6 10 11]),1) pool(1) short(1) credit(1) maxWait max([a.jobs.delivered])]);
            fprintf(f,'\n');
        end
    end
    disp(seed)
end
end
