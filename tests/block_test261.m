function check = block_test261(varargin)
% BLOCK_TEST261  Exercise all numerical callbacks without a Simulink host.
% Run from the project root after addpath('tests'). Arguments match aisle261.
% A pass does not validate the block library, solver or .slx compilation.
root = fileparts(fileparts(mfilename('fullpath')));
addpath(root,fullfile(root,'native'));
[K,X,c,U] = aisle261(varargin{:});
sensor = MockBlock261(c,1);
policy = MockBlock261(c,2);
process = MockBlock261(c,3);
gauges = MockBlock261(c,4);
N = size(X,2);
states = zeros(N,c.nx);
actions = zeros(N,c.nu);
kpis = zeros(N,11);
x = c.x0(:);
for i = 1:N
    states(i,:) = x.';
    kpis(i,:) = gauges.run(x).';
    z = sensor.run(x);
    u = policy.run(z);
    actions(i,:) = u.';
    y = process.run([z;u]);
    if i==1 || i==ceil(N/2) || i==N
        % Solvers may evaluate Outputs more than once before accepting a step.
        assert(isequal(sensor.run(x),z) && isequal(policy.run(z),u));
        assert(isequal(process.run([z;u]),y) && isequal(gauges.run(x),kpis(i,:).'));
    end
    x = y;
end
assert(isequal(policy.run(sensor.run(c.x0(:))),actions(1,:).'));
t = (0:N-1)'*2;
check = check_logs261(t,states,actions,kpis,X,U,K);
check.file = '';
check.host = 'mock callbacks';
% Corrupt each log independently. Include loss of the terminal sample and
% a nonfinite score that a plain absolute-tolerance check could overlook.
args = {t,states,actions,kpis,X,U,K};
for j = 1:4
    broken = args;
    broken{j}(ceil(N/2),1) = broken{j}(ceil(N/2),1)+1;
    expect_failure(broken,'Aisle261:LogMismatch');
end
broken = args;
broken{3}(1,end-4) = NaN;
expect_failure(broken,'Aisle261:LogMismatch');
broken = args;
broken{2} = states(1:end-1,:);
expect_failure(broken,'Aisle261:LogShape');
fprintf('PASS mock callbacks | %d samples | %d states | %d actions | 11 KPIs | 6 corruptions rejected\n',...
    N,c.nx,c.nu);
end

function expect_failure(args,expected)
try
    check_logs261(args{:});
catch problem
    if strcmp(problem.identifier,expected),return;end
    rethrow(problem);
end
error('Aisle261:NegativeTest','Corrupted simulation log passed validation.');
end
