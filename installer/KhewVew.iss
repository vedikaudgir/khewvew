#ifndef AppVersion
  #error AppVersion must be supplied, for example /DAppVersion=0.1.0
#endif
#ifndef SourceRoot
  #define SourceRoot ".."
#endif

[Setup]
AppId={{B56DA87A-257B-4ED1-A513-AD0EAFB4D450}
AppName=KhewVew
AppVersion={#AppVersion}
AppPublisher=KhewVew
SetupIconFile={#SourceRoot}\build\icons\KhewVew.ico
DefaultDirName={localappdata}\Programs\KhewVew
DefaultGroupName=KhewVew
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir={#SourceRoot}\dist\installer
OutputBaseFilename=KhewVew-Setup-{#AppVersion}
UninstallDisplayName=KhewVew
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "{#SourceRoot}\dist\KhewVew\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\KhewVew"; Filename: "{app}\KhewVew.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\KhewVew"; Filename: "{app}\KhewVew.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\KhewVew.exe"; Description: "Launch KhewVew"; Flags: nowait postinstall skipifsilent
