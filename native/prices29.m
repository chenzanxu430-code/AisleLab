function [w,z]=prices29(theta,pending,moving,queued,urgent,issued,k)
%PRICES29 Six current observables -> five tanh units -> ten bounded prices.
% No future releases, seed, map ID, future outage flags or terminal values.
z=[min(pending,64)/32-1 min(moving,96)/48-1 min(queued,24)/12-1 ...
   min(urgent,4)/2-1 issued/96-1 (k-16)/8];
hidden=tanh([z 1]*reshape(theta(1:35),7,5));
action=tanh([hidden 1]*reshape(theta(36:95),6,10));
% Distance, tail, age, slot, loaded trip, return, queue, overlap, rush, drain.
w=[.52 .20 .11 .82 .85 .44 .45 .70 .55 .045]+ ...
    [.47 .95 .11 .68 .45 .43 .45 .68 .52 .045].*action;
end
