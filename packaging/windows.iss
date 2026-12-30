[Setup]
AppId=com.vasya.ai
AppName=Vasya AI
AppVersion=0.7.0 Beta 3
VersionInfoVersion=0.7.0.3
DefaultDirName={localappdata}\Programs\Vasya AI
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\build\packaging\release
OutputBaseFilename=Vasya-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\Vasya AI.exe
CloseApplications=yes
RestartApplications=no
DisableProgramGroupPage=yes

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\build\packaging\dist\Vasya AI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Vasya AI"; Filename: "{app}\Vasya AI.exe"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "Vasya AI"; ValueType: none; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\Vasya AI.exe"; Description: "{cm:LaunchProgram,Vasya AI}"; Flags: nowait postinstall skipifsilent
