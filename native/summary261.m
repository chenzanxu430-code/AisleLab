function s=summary261(x,c)
% Only actual conveyor exits count toward the shipping metric.
J=x(7+10*c.n:end-3);assert(all(J>0 & J<=x(1)));
lag=J-c.release;plain=sort(lag(c.rush==0));rush=lag(c.rush==1);
s.finish=max(J);s.rate=100*c.J/s.finish;s.wh=(x(4)/.9+x(end))/3600/c.J;
s.rush=mean(rush);s.ordinary=plain(ceil(.95*numel(plain)));
s.p99=plain(ceil(.99*numel(plain)));s.maximum=plain(end);
s.utility=s.rate-26*(s.wh-8.4)-1.3*(s.rush-66)-.48*(s.ordinary-175);
s.wait=x(5);s.clear=x(1);
end
