classdef MockBlock261 < handle
    % Minimal callback harness. No diagram, solver or Simulink objects.
    properties
        NumDialogPrms
        DialogPrmsTunable
        DialogPrm
        NumInputPorts
        NumOutputPorts
        InputPort
        OutputPort
        SampleTimes
        outputs
    end
    methods
        function obj = MockBlock261(c,role)
            obj.DialogPrm = struct('Data',{c,role});
            block261(obj);
            assert(obj.NumDialogPrms==2 && obj.NumInputPorts==1 && obj.NumOutputPorts==1);
            assert(isequal(obj.SampleTimes,[2 0]) && obj.InputPort.DirectFeedthrough);
            assert(obj.InputPort.DatatypeID==0 && obj.OutputPort.DatatypeID==0);
            assert(isa(obj.outputs,'function_handle'));
        end
        function SetPreCompInpPortInfoToDynamic(obj)
            obj.InputPort = struct('Data',[]);
        end
        function SetPreCompOutPortInfoToDynamic(obj)
            obj.OutputPort = struct('Data',[]);
        end
        function RegBlockMethod(obj,name,callback)
            assert(strcmp(name,'Outputs'));
            obj.outputs = callback;
        end
        function y = run(obj,x)
            assert(isequal(size(x),[obj.InputPort.Dimensions 1]));
            obj.InputPort.Data = x;
            obj.OutputPort.Data = [];
            callback = obj.outputs;
            callback(obj);
            y = obj.OutputPort.Data;
            assert(isa(y,'double') && isreal(y) && all(isfinite(y)));
            assert(isequal(size(y),[obj.OutputPort.Dimensions 1]));
        end
    end
end
