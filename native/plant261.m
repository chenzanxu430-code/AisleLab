function y=plant261(x,u,c)
% One synchronous physical tick. Resource locks belong to the plant.
% Job states: 0 unassigned, -1 on robot, positive = belt exit time.
n=c.n;t=x(1);R=reshape(x(7:6+n*10),n,10);J=x(7+n*10:end-3);
A=reshape(u(3:2+4*n),n,4);cap=u(1);if cap~=8 && cap~=16 && cap~=24,error('Aisle27:Capacity','Unknown admission limit.');end
if ~all(isfinite(u)) || any(A(:)~=floor(A(:))) || any(A(:)<0) || any(A(:,1)>c.J)
    error('Aisle27:Input','Invalid command.');
end
if any(A(:,1)==0 & any(A(:,2:4)~=0,2)),error('Aisle27:Input','Missing job.');end 
for i=find(A(:,1)>0)'
    j=A(i,1);q=A(i,2);b=A(i,3);
    assert((A(i,4)==1 || A(i,4)==2) && J(j)==0&&c.release(j)<=t&&R(i,1)==0&&min(q,b)>=1&&max(q,b)<=cap);
    R(i,:)=[1 c.fromHome(j,i) j q b R(i,6) c.toQC(j,q) c.toPack(q,b) c.back(b,i) A(i,4)];
    J(j)=-1;
end
for s=[4 7]
    col=4+(s==7);occupied=false(24,1);used=R(R(:,1)==s+1,col);
    occupied(used)=true;
    if nnz(occupied)~=numel(used), error('Aisle27:Station','Station booked twice.');end
    if s==7 && c.disturb && t>=72 && t<112,occupied(1:6)=true;end
    for i=find(R(:,1)==s)'
        g=R(i,col);
        if ~occupied(g)
            R(i,1)=s+1;R(i,2)=8+3*(s==7);occupied(g)=true;
        end
    end
end
p=R(:,1);charging=p==10;
frozen=c.disturb & ((p==8 & R(:,5)<=6 & t>=72 & t<112) | (p==3 & t>=42 & t<50));
waiting=p==4 | p==7 | frozen;
energy=64*double(p>0 & p<10);
moving=(p==1 | p==3 | p==6 | p==9) & ~frozen;
payload=zeros(n,1);loaded=p==3 | p==6;
payload(loaded)=c.kg(R(loaded,3));
energy(moving)=c.lookup(1+payload(moving));
% Maintain drained resources until scheduled service has finished.
pairs=max([cap;R(p>0 & p<=8,5);R(p>0 & p<=5,4)]);
facility=2*(36*pairs+160*sum(p==5)+360*sum(p==8 & ~frozen)+70*sum(J>t));
R(:,6)=min(648000,R(:,6)-energy+2160*charging);
if any(R(:,6)<64800),error('Aisle27:Battery','Battery reserve breached');end
R(charging & R(:,6)==648000,1)=0;
work=p>0 & p<10 & ~waiting;R(work,2)=R(work,2)-1;
finished=work & R(:,2)==0;
for i=find(finished)'
    switch p(i)
        case 1,R(i,1:2)=[2 4];
        case 2,R(i,1:2)=[3 R(i,7)];
        case 3,R(i,1)=4;
        case 5,R(i,1:2)=[6 R(i,8)];
        case 6,R(i,1)=7;
        case 8
            assert(J(R(i,3))==-1);
            J(R(i,3))=t+1+8;R(i,1:2)=[9 R(i,9)];
        case 9
            soc=R(i,6);R(i,:)=0;R(i,6)=soc;R(i,1)=10*(soc<.18*648000);
    end
end
last=x(6);if any(J==t+1),last=t+1;end
y=[t+1;u(1:2);x(4)+sum(energy);x(5)+sum(waiting);last;R(:);J;x(end-2)+(u(end-5)==2);x(end-1)+u(end-6);x(end)+facility];
end

