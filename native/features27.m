function z=features27(x,c)
%FEATURES27 Reconstruct a differing post-release proposal before any intervention.
n=c.n; t=x(1);R=reshape(x(7:6+10*n),n,10);J=x(7+10*n:end-3);
u=control261(x,c);
assert(u(end-5)>0 && all(c.release<=t));
[A,B,f]=propose261(c,R,J,t,u(1),find(J==0),find(R(:,1)==0));
z=describe27(f,A,B);
end
