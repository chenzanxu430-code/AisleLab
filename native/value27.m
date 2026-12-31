function [score,sd,raw,parts]=value27(z,w)
%VALUE27 Calibrated advantage of taking B on this observation.
% Ensemble spread describes disagreement, not a confidence interval.
z=reshape(z,1,[]);
assert(numel(z)==55 && all(isfinite(z)) && w.fleet==z(40),'Bad V27 observation.');
a=max(-4,min(4,(z-w.mu(:)')./w.scale(:)'));
v=zeros(numel(w.member),5);
for j=1:numel(w.member)
    m=w.member(j);
    v(j,:)=(tanh(a*m.w1+m.b1(:)')*m.w2+m.b2(:)').*w.sy(:)';
end
votes=.5*(sum(v(:,1:4),2)+v(:,5));
parts=mean(v(:,1:4),1);raw=mean(votes);sd=sqrt(mean((votes-raw).^2));
score=raw+w.bias+w.risk*sd;
assert(all(isfinite([score sd raw parts])));
end
