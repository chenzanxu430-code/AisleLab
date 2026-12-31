function block39(block)
%BLOCK39 Stateless dispatch function. Two Unit Delay blocks own feedback.
block.NumDialogPrms=1;
block.DialogPrmsTunable={'Nontunable'};
c=block.DialogPrm(1).Data;
block.NumInputPorts=2;
block.NumOutputPorts=3;
block.SetPreCompInpPortInfoToDynamic;
block.SetPreCompOutPortInfoToDynamic;
inputs=[c.nx c.nm38];outputs=[c.nu38 c.nm38 c.nd38];
for i=1:2
    block.InputPort(i).Dimensions=inputs(i);
    block.InputPort(i).DatatypeID=0;
    block.InputPort(i).Complexity='Real';
    block.InputPort(i).DirectFeedthrough=true;
end
for i=1:3
    block.OutputPort(i).Dimensions=outputs(i);
    block.OutputPort(i).DatatypeID=0;
    block.OutputPort(i).Complexity='Real';
end
block.SampleTimes=[2 0];
block.RegBlockMethod('Outputs',@step);
end

function step(block)
x=block.InputPort(1).Data;m=block.InputPort(2).Data;
[u,next,d]=control39(x(:),m(:),block.DialogPrm(1).Data);
block.OutputPort(1).Data=u(:);
block.OutputPort(2).Data=next(:);
block.OutputPort(3).Data=d(:);
end
