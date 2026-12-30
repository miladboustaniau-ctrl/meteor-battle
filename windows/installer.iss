[Setup]
AppName=Meteor Battle
AppVersion=1.0
DefaultDirName={autopf}\MeteorBattle
DefaultGroupName=Meteor Battle
OutputBaseFilename=MeteorBattleSetup
PrivilegesRequired=admin
[Files]
Source: "dist\MeteorBattle.exe"; DestDir: "{app}"
[Icons]
Name: "{group}\Meteor Battle"; Filename: "{app}\MeteorBattle.exe"
Name: "{autodesktop}\Meteor Battle"; Filename: "{app}\MeteorBattle.exe"
[Run]
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""MeteorBattle"" dir=in action=allow protocol=UDP localport=5005"; Flags: runhidden
[UninstallRun]
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""MeteorBattle"""; Flags: runhidden; RunOnceId: "fw"
