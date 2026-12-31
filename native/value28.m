function [score,sd,priority,hits]=value28(z,h)
%VALUE28 Supervised B-A advantage, inter-model spread, expected realizable
% gain of checking A, and the raw acceptance indicator estimate.
z=z(:)'; assert(numel(z)==55 && all(isfinite(z)) && z(40)==h.n);
a=max(-3,min(3,(z-h.mu(:)')./h.sc(:)'));
votes=zeros(numel(h.net),3);
for i=1:numel(h.net)
    m=h.net(i);
    votes(i,:)=(tanh(a*m.W+m.bias(:)')*m.Q+m.offset(:)').*h.sy(:)';
end
pred=mean(votes,1);
score=pred(1);sd=sqrt(mean((votes(:,1)-score).^2));
hits=max(0,min(1,pred(3)));priority=max(0,pred(2));
assert(all(isfinite([score sd priority hits])));
end
