% Entry point for the Global Student Challenge host check.
addpath(fileparts(mfilename('fullpath')));
load_system('simulink');
r35=demo35('host');
assert(strcmp(r35.proof.host,'Simulink normal mode verified'));
fprintf('Neural35 model: %s.slx\n',r35.proof.model);
fprintf('Evidence: %s\n',r35.folder);
