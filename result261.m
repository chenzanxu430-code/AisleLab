function r=result261(varargin)
%RESULT261 Bundle a run with terminal metrics and controller counters.
[K,X,c,U]=aisle261(varargin{:});
stats=summary261(X(:,end),c);flags=U(end-5,:);
stats.pairs=sum(flags>0);stats.swaps=sum(U(end-2,:));stats.reviews=sum(flags==2);
d=sum(X(7+10*c.n:end-3,:)~=0,1);
stats.work=2*sum(c.J-d(flags==2));assert(stats.work<=64 && stats.reviews<=2);
stats.steps=sum(U(end-6,:));
stats.eligible=nnz(flags>0 & X(1,:)>=112 & K(:,2)'<=16);
stats.overrides=nnz(flags==2 & U(end-2,:)==0);
r=struct('K',K,'X',X,'c',c,'U',U,'stats',stats);
end
