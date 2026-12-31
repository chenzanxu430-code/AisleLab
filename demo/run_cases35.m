function [report,traces]=run_cases35()
%RUN_CASES35 Replay two bursts. No Simulink session or graphics needed.
%   From the package root, run
%   addpath('demo')
%   [report,traces] = run_cases35;
%   traces(2).Fixed35.jobs(192)
here=fileparts(mfilename('fullpath')); root=fileparts(here);
previous=path; restore=onCleanup(@()path(previous)); %#ok<NASGU>
addpath(root,here);
% Choose the first additional, clean, shifted, outage-free window by ID.
% This is an illustration chosen after analysis. No performance filter.
w=dlmread(fullfile(root,'data','windows35.csv'),',',1,0);
eligible=w(:,5)==1 & w(:,6)==1 & w(:,4)>0 & w(:,8)==0;
seeds=[974958 min(w(eligible,1))];
assert(isequal(seeds,[974958 974230]),'Check the frozen window index.');
policies={'Neural34','Neural35','Fixed35'};
refs={'Neural34.csv','simulink-kpis.csv','fixed35-kpis.csv'};
fprintf('128 robots, layout 8, burst release, 192 orders, two seconds per tick\n');
fprintf('Throughput in exits per 100 ticks. Latencies in seconds.\n');
for i=1:2
    seed=seeds(i); report(i).seed=seed; %#ok<AGROW>
    fprintf('\nWindow %d | %d releases shifted to tick 52\n',seed,w(w(:,1)==seed,4));
    fprintf('Method      Rate     Wh/order  RushMean  P95  P99  Max   Reviews Steps\n');
    for k=1:3
        name=policies{k};
        r=case35(128,seed,8,true,name);
        z=trace35(r); traces(i).(name)=z; %#ok<AGROW>
        s=r.stats;
        fprintf('%-9s %8.3f  %9.6f  %8.2f %4d %4d %4d %7d %5d\n', ...
            name,s.rate,s.wh,2*s.rush,2*s.ordinary,2*s.p99,2*s.maximum,s.reviews,s.steps);
        errorMax=[]; reference='';
        if i==1
            reference=refs{k};
            saved=dlmread(fullfile(root,'evidence',reference),',',double(k<3),0);
            assert(isequal(size(r.K),size(saved)));
            errorMax=max(abs(saved(:)-r.K(:)));
            assert(errorMax<1e-9,'Reference mismatch in %s',reference);
        end
        report(i).scores(k)=struct('policy',name,'stats',s,'reference',reference,...
            'maxReferenceError',errorMax,'samples',size(r.K,1)); %#ok<AGROW>
    end
    if i==1
        fprintf('Matched all 11 columns of the saved MATLAB and Simulink CSVs.\n');
    end
    % r is the Fixed35 replay. Re-evaluate A and B from the same plant state.
    reviewed=z.reviewTicks;
    assert(numel(reviewed)==2 && strcmp(r.c.mode,'Fixed35'));
    for k=1:numel(reviewed)
        d=review31(r,reviewed(k)); choice='A'; if d.usedB, choice='B'; end
        fprintf('Tick %d | kept %s | branch lengths %d + %d\n',...
            d.tick,choice,d.lengths(1),d.lengths(2));
        report(i).reviews(k)=struct('tick',d.tick,'choice',choice,'branches',d.lengths,...
            'A',d.A,'B',d.B,'outcomes',d.trial); %#ok<AGROW>
        if ~d.usedB
            assert(isequal(d.A(:,2),d.B(:,2)));
            for j=find(any(d.A~=d.B,2))'
                fprintf('  Robot %d | B job/QC/pack %d/%d/%d -> A %d/%d/%d\n',...
                    d.A(j,2),d.B(j,[1 3 4]),d.A(j,[1 3 4]));
            end
        end
    end
    old=traces(i).Neural35.jobs; new=traces(i).Fixed35.jobs;
    assert(isequal([old.release],[new.release]) && isequal([old.urgent],[new.urgent]));
    delta=2*([new.delivered]-[old.delivered]);
    changed=find(delta~=0);
    report(i).changedOrders=[changed(:) delta(changed)']; %#ok<AGROW>
    fprintf('Neural35 -> Fixed35 | %d earlier, %d unchanged, %d later\n',...
        nnz(delta<0),nnz(delta==0),nnz(delta>0));
    for j=changed
        fprintf('  Job %3d | exit tick %3d -> %3d | %+d seconds\n',...
            j,old(j).delivered,new(j).delivered,delta(j));
    end
end
% Freeze the observed trade-offs and expose regressions in either direction.
assert(isequal(traces(1).Neural35.ticks,traces(1).Fixed35.ticks));
assert(isequal(traces(1).Neural35.jobs,traces(1).Fixed35.jobs));
assert(isempty(traces(1).Fixed35.overrideTicks));
assert(isequal(traces(2).Fixed35.overrideTicks,116));
assert(isequal(report(2).changedOrders,[128 18;156 -10;178 -2;185 -10;190 10;192 -60]));
fprintf('\nChecks passed. Fixed35 incurs additional branch simulation work.\n');
end
