function check = check_logs261(t,states,actions,kpis,X,U,K)
% CHECK_LOGS261  Compare every Simulink sample against the native path.
% Logged matrices are sample-major. Native X and U are channel-major.
% No resampling, inferred orientation, terminal cropping or time offset.
assert(size(X,2)==size(K,1) && size(U,2)==size(K,1) && size(K,2)==11);
assert(isequal(K(:,1),(0:size(K,1)-1)') && isequal(X(1,:)',K(:,1)));
assert(size(U,1)>=12 && mod(size(U,1)-9,4)==0);
compare('time',t,2*K(:,1),[]);
compare('state',states,X.',[]);
% Only the score and ensemble spread are floating diagnostics. Preserve
% exact comparisons for capacity, assignment IDs, flags and review choices.
na = size(U,1);
da = compare('action',actions,U.',[na-4 na-3]);
dk = compare('KPI',kpis,K,[8 9]); % minimum charge percentage and energy
check = struct('samples',size(X,2),'nStates',size(X,1),'nActions',na,...
    'stateMatch',true,'actionMatch',true,'kpiMatch',true,...
    'maxActionError',da,'maxKpiError',dk,...
    'time',t,'states',states,'actions',actions,'kpis',kpis);
end

function peak = compare(label,measured,reference,floatChannels)
if ~isnumeric(measured) || ~isreal(measured) || ~isequal(size(measured),size(reference))
    error('Aisle261:LogShape','Expected a %d by %d real %s log. Actual size %s.',...
        size(reference,1),size(reference,2),label,mat2str(size(measured)));
end
err = abs(measured-reference);
bad = err~=0;
if ~isempty(floatChannels)
    bad(:,floatChannels) = err(:,floatChannels)>1e-9;
end
bad = bad | ~isfinite(err);
row = find(any(bad,2),1);
if ~isempty(row)
    col = find(bad(row,:),1);
    error('Aisle261:LogMismatch',...
        '%s mismatch at tick %d, column %d. Expected %.16g, observed %.16g.',...
        label,row-1,col,reference(row,col),measured(row,col));
end
peak = max(err(:));
end
