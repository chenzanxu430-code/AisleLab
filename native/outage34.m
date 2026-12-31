function b=outage34(seed)
%OUTAGE34 Preserve the original outage condition for reused windows.
if seed<972001 || seed>974227,b=mod(seed,2);return;end
f=fullfile(fileparts(fileparts(mfilename('fullpath'))),'data','windows34.csv');
persistent lookup stamp
s=dir(f);key={f,s.bytes,s.datenum};
if isempty(lookup) || ~isequal(key,stamp)
    lookup=dlmread(f,',',1,0);stamp=key;
end
r=lookup(seed-972000,:);
assert(r(1)==seed && ismember(r(8),[0 1]) && r(8)==mod(r(7)+(r(7)==0)*seed,2));
b=r(8);
end
