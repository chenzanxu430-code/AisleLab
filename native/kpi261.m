function a=kpi261(x,c)
n=c.n;t=x(1);R=reshape(x(7:6+10*n),n,10);J=x(7+10*n:end-3);
a=[t sum(c.release<=t & J==0) sum(J>0 & J<=t) x(2) sum(R(:,1)>0 & R(:,1)<10) sum(R(:,1)==5) sum(R(:,1)==8) min(R(:,6))/6480 (x(4)/.9+x(end))/3600 x(5) x(6)];
end

