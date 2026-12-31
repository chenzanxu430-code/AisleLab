function [level,features]=select33(c,pending,available,remaining,t)
%SELECT33 Integer expert index 0..8. Inputs use visible work and geometry only.
features=[c.geo33 min(numel(pending),128)/64-1 min(available,16)/8-1 ...
    min(nnz(c.rush(pending)),8)/4-1 min(remaining,96)/48-1 min(t-c.release(pending(1)),96)/48-1];
if strcmp(c.mode,'NoGate33'),level=4;return;end
if strcmp(c.mode,'NoGeo33'),features(1:3)=0;end
if strcmp(c.mode,'NoLive33'),features(4:8)=0;end
w=c.net33;y=w(41);
for i=1:4
    a=w(9*i);
    for j=1:8,a=a+features(j)*w(9*(i-1)+j);end
    y=y+w(36+i)*tanh(a);
end
level=round(4+4*tanh(y));
end
