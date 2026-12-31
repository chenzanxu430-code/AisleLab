function summary=compare40
%COMPARE40 Replay nine policy labels on three selected inputs.
% Run in a full copy of AisleLab with v40/case_orders40.csv present.
% NoFast40 and Main40 intentionally share the MATLAB dispatch calculation.
% The optional CPU shortcut exists only in the benchmark executable.
folder=fileparts(fileparts(mfilename('fullpath')));
ledger=fullfile(folder,'case_orders40.csv');
labels={'Carry36','Main38','Main39','Fixed39','NoGroup40','NoSlack40',...
    'NoRoute40','NoFast40','Main40'};
h=fopen(ledger,'rt');assert(h>=0,'Missing case_orders40.csv.');
guard=onCleanup(@()fclose(h)); %#ok<NASGU>
assert(strcmp(strtrim(fgetl(h)),'seed,layout,pulse,id,release,rush,g,h,v,c,a,b,d,e,f'));
data=fscanf(h,'%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d',[15 Inf]).';
assert(isequal(size(data),[144*192 15]));
idx=0;
for key=[974125 8 0;974189 5 0;972128 8 1]'
    rows=data(all(data(:,1:3)==key.',2),:);
    rows=sortrows(rows,4);
    assert(isequal(rows(:,4),(1:192)'));
    for k=1:numel(labels)
        r=case40(128,key(1),key(2),key(3),labels{k});
        assert(isequal(rows(:,5:6),[r.c.release r.c.rush]));
        assert(isequal(rows(:,6+k),r.X(7+10*r.c.n:end-3,end)),...
            'Exit times differ for %d %s.',key(1),labels{k});
        if k==8,old=r;end
        if k==9
            assert(isequal(old.X,r.X) && isequal(old.U,r.U) && isequal(old.K,r.K));
        end
        [~,ticks,ids]=find(r.U(3:2+r.c.n,:));
        assert(isequal(sort(ids),(1:192)'));
        before=zeros(192,1);before(ids)=ticks-1-r.c.release(ids);
        s=sort(before(r.c.rush==0));
        idx=idx+1;
        summary(idx)=struct('window',key(1),'layout',key(2),'pulse',key(3),... %#ok<AGROW>
            'policy',labels{k},'stats',r.stats,'pre95',s(ceil(.95*end)),...
            'pre99',s(ceil(.99*end)),'premax',s(end),'pre120',nnz(s>60),'pre180',nnz(s>90));
    end
    fprintf('PASS 40 | window %d | layout %d | burst %d | 1728 exits\n',key(1),key(2),key(3));
end
end
