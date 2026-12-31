function plantBlock38(block)
%PLANTBLOCK38 Verify dispatch and service commands in the physical loop.
block.NumDialogPrms=1;
block.DialogPrmsTunable={'Nontunable'};
c=block.DialogPrm(1).Data;
block.NumInputPorts=1;
block.NumOutputPorts=1;
block.SetPreCompInpPortInfoToDynamic;
block.SetPreCompOutPortInfoToDynamic;
block.InputPort(1).Dimensions=c.nx+c.nu38;
block.InputPort(1).DatatypeID=0;
block.InputPort(1).Complexity='Real';
block.InputPort(1).DirectFeedthrough=true;
block.OutputPort(1).Dimensions=c.nx;
block.OutputPort(1).DatatypeID=0;
block.OutputPort(1).Complexity='Real';
block.SampleTimes=[2 0];
block.RegBlockMethod('Outputs',@advance);
end

function advance(block)
c=block.DialogPrm(1).Data;
v=block.InputPort(1).Data;v=v(:);
block.OutputPort(1).Data=plant38(v(1:c.nx),v(c.nx+1:end),c);
end
