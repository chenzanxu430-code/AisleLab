function z=observe261(x,c)
% Assimilate a timestamped dock BMS reading before the next command.
% Reject an impossible dock event instead of teleporting a moving robot.
z=x;
if isempty(c.bms),return;end
rows=c.bms(c.bms(:,1)==2*x(1),:);
for k=1:size(rows,1)
    i=rows(k,2);soc=rows(k,3);
    phase=6+i;charge=6+5*c.n+i;
    assert(z(phase)==0 || z(phase)==10,'Reading requires a docked robot');
    z(charge)=round(648000*soc/100);
    if soc<18,z(phase)=10;elseif soc==100,z(phase)=0;end
end
end

