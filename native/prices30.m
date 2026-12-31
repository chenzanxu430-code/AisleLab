function [w,z]=prices30(theta,z,mode)
%PRICES30 Evaluate all pending jobs. w is integer thousandths by order.
% Feature columns: urgent, closed-batch tail, local pressure, recent arrivals.
% Mode masks restrict only the network. Physical admission and queues remain.
if nargin<3,mode='Dynamic30';end
assert(numel(theta)==66 && size(z,2)==4);
theta=theta(:);
if any(strcmp(mode,{'Constant30','Frozen30'}))
    z(:)=0;
elseif strcmp(mode,'NoTraffic30')
    z(:,3)=0;
elseif strcmp(mode,'NoDemand30')
    z(:,[1 2 4])=0;
end
% Accumulate each dot product in its declared order, including the output
% bias first. This matches the row-major predictor in tools/fast30.cpp.
a=reshape(theta(11:26),4,4);
b=reshape(theta(27:66),4,10);
h=zeros(size(z));
for i=1:4,h=h+z(:,i).*a(i,:);end
h=tanh(h);
logits=repmat(theta(1:10)',size(z,1),1);
for i=1:4,logits=logits+h(:,i).*b(i,:);end
% Anchor, long job, age, return, slot, home, coarse, ETA, intra-batch, drain.
center=[450 250 120 500 800 550 320 900 1250 40];
half  =[450 1250 120 500 780 550 320 880 1250 40];
w=round(center+half.*tanh(logits));
end
