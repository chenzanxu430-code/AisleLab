function [score,mean5,sd,correction,votes] = value261(route,station,ctx,w)
%VALUE261 Frozen V26 H26 joint scorer for the all-orders-released stage.
%   Route and station features are differences B minus A. Context field
%   2 is the number of jobs dispatched so far. Pass unstandardized vectors.
%   Use B only when score > 0, subject to the caller's feasibility checks.
%   mean5 gives the value and four predicted contributions (rate, energy,
%   rush, ordinary P95). sd is population spread across the three values.
%   Load w once from value261.json. This function uses no training data,
%   saved actions, future events, toolboxes, or persistent mutable state.

r = checkedRow(route,27);
s = checkedRow(station,14);
c = checkedRow(ctx,15);
zr = standardize(r,w.route);
zs = standardize(s,w.station);
zc = standardize(c,w.ctx);

heads = zeros(3,5);
for k = 1:3
    m = w.members(k);
    a = tanh(affine(zr,m.r));
    b = tanh(affine(zs,m.s));
    h = tanh(affine([a b a.*b zc],m.mix));
    heads(k,:) = affine(h,m.out);
end
mean5 = mean(heads,1);
votes = heads(:,1).';
sd = sqrt(mean((votes-mean5(1)).^2));

% Use RAW input differences for the action head. In the original search
% only a closed-stage proposal with all 192 releases known uses this path.
% Its first (open-stage) coefficient is therefore multiplied by zero.
d = c(2);
x = [0, d<145, d>=145 && d<173, d>=173, ...
    clip(-r(4)/14,2), clip(r(15)-r(16)/60,2), ...
    clip(r(21)/14,2), clip(r(7)/16,2), ...
    -clip(r(12),1), -clip(r(24)/10,1), ...
    clip(mean5(2),1), clip(mean5(5),1)];
correction = x*w.policy(:);
score = mean5(1)+correction;
if ~all(isfinite([score mean5 sd correction]))
    error('AisleLab:InvalidValue','The learned scorer produced a nonfinite result.');
end
end

function x = checkedRow(x,n)
if ~(isnumeric(x) && isreal(x) && isvector(x) && numel(x)==n && all(isfinite(x(:))))
    error('AisleLab:InvalidFeatures','Expected a finite real feature vector of length %d.',n);
end
x = double(x(:).');
end

function z = standardize(x,p)
z = clip((x-p.mu(:).').*p.sc(:).',5);
end

function y = affine(x,p)
% The JavaScript exporter stores one contiguous weight row per OUTPUT.
y = x*reshape(p.w,numel(x),numel(p.b))+p.b(:).';
end

function y = clip(x,b)
y = max(-b,min(b,x));
end
