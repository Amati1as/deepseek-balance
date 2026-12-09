#ifndef MyAppVersion
  #define MyAppVersion "2.0.0"
#endif

[Setup]
AppId={{8E3C6B42-4D9A-4F62-9B11-7D5F8A21C309}
AppName=DeepSeek Balance
AppVersion={#MyAppVersion}
AppPublisher=Amati1as
AppPublisherURL=https://github.com/Amati1as/deepseek-balance
AppSupportURL=https://github.com/Amati1as/deepseek-balance/issues
DefaultDirName={autopf}\DeepSeek Balance
DefaultGroupName=DeepSeek Balance
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=DeepSeekBalance-Setup-v{#MyAppVersion}
SetupIconFile=..\assets\deepseek_balance.ico
UninstallDisplayIcon={app}\DeepSeekBalance.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\DeepSeekBalance\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\DeepSeek Balance"; Filename: "{app}\DeepSeekBalance.exe"
Name: "{group}\{cm:UninstallProgram,DeepSeek Balance}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\DeepSeek Balance"; Filename: "{app}\DeepSeekBalance.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\DeepSeekBalance.exe"; Description: "{cm:LaunchProgram,DeepSeek Balance}"; Flags: nowait postinstall skipifsilent
