function [joules,power,speed,t]=drive261(payload)
% Midpoint quadrature on a rest-to-rest trapezoid. Each row is one payload.
t=(.5:19.5)*.1;accel=(1.4/1.3)/.7;
speed=accel*min(.7,min(t,2-t));
a=accel*((t<.7)-(t>1.3));
traction=(205+payload(:))*((a+.02*9.81).*speed);
power=32+max(traction,0)/.84+.42*min(traction,0);
joules=round(sum(power,2)*.1);
end

