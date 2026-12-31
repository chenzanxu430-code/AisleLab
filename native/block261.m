function block261(block)
% BLOCK261  Pure Level-2 MATLAB S-function for the four warehouse blocks.
% Parameters are the immutable scenario and the block role. The Unit Delay
% owns all state, so repeated Outputs calls at one sample are idempotent.
block.NumDialogPrms = 2;
block.DialogPrmsTunable = {'Nontunable', 'Nontunable'};
c = block.DialogPrm(1).Data;
role = block.DialogPrm(2).Data;
switch role
    case 1, widths = [c.nx c.nx];       % Fleet measurement
    case 2, widths = [c.nx c.nu];       % Dispatch
    case 3, widths = [c.nx+c.nu c.nx];  % Plant
    case 4, widths = [c.nx 11];         % Indicators
    otherwise, error('Aisle261:Role','Unknown warehouse block role.');
end
block.NumInputPorts = 1;
block.NumOutputPorts = 1;
block.SetPreCompInpPortInfoToDynamic;
block.SetPreCompOutPortInfoToDynamic;
block.InputPort(1).Dimensions = widths(1);
block.InputPort(1).DatatypeID = 0;
block.InputPort(1).Complexity = 'Real';
block.InputPort(1).DirectFeedthrough = true;
block.OutputPort(1).Dimensions = widths(2);
block.OutputPort(1).DatatypeID = 0;
block.OutputPort(1).Complexity = 'Real';
block.SampleTimes = [2 0];
block.RegBlockMethod('Outputs', @compute);
end

function compute(block)
c = block.DialogPrm(1).Data;
v = block.InputPort(1).Data;
v = v(:);
switch block.DialogPrm(2).Data
    case 1
        y = observe261(v,c);
    case 2
        y = control261(v,c);
    case 3
        y = plant261(v(1:c.nx),v(c.nx+1:end),c);
    case 4
        y = kpi261(v,c);
end
block.OutputPort(1).Data = y(:);
end
