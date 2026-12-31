function block36(block)
%BLOCK36 Stateless review function. Two Unit Delay blocks own feedback.
block.NumDialogPrms=1;
block.DialogPrmsTunable={'Nontunable'};
c=block.DialogPrm(1).Data;
block.NumInputPorts=2;
block.NumOutputPorts=3;
block.SetPreCompInpPortInfoToDynamic;
block.SetPreCompOutPortInfoToDynamic;
inputs=[c.nx c.nm36];outputs=[c.nu c.nm36 c.nd36];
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
[u,next,d]=control36(x(:),m(:),block.DialogPrm(1).Data);
block.OutputPort(1).Data=u(:);
block.OutputPort(2).Data=next(:);
block.OutputPort(3).Data=d(:);
end
