; Compile with ISCC /DPayloadDir="absolute candidate directory" desktop-installer.iss
#ifndef PayloadDir
  #error PayloadDir is required
#endif
#ifndef Launcher
  #define Launcher "desktop-launch.pyw"
#endif
#ifndef InstallerName
  #define InstallerName "Zhixing-Setup-Trial"
#endif
[Setup]
AppId={{B907DB65-AF61-4913-9B94-46BD6B916F95}
AppName=知行学习助手（试用版）
AppVersion=0.1.0
DefaultDirName={localappdata}\Programs\Zhixing
DefaultGroupName=知行
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
DisableDirPage=no
OutputDir=..\output\installer
OutputBaseFilename={#InstallerName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\runtime\pythonw.exe
CloseApplications=yes

[Tasks]
Name: desktopicon; Description: "创建桌面快捷方式"; Flags: unchecked

[Files]
Source: "{#PayloadDir}\runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PayloadDir}\backend\*"; DestDir: "{app}\backend"; Excludes: "data\*,__pycache__\*,*.pyc"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PayloadDir}\frontend\*"; DestDir: "{app}\frontend"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PayloadDir}\docs\*"; DestDir: "{app}\docs"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PayloadDir}\scripts\*"; DestDir: "{app}\scripts"; Excludes: "__pycache__\*,*.pyc"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PayloadDir}\release.json"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\知行"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\scripts\{#Launcher}"""; WorkingDir: "{app}"
Name: "{autodesktop}\知行"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\scripts\{#Launcher}"""; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\scripts\{#Launcher}"""; Description: "启动知行"; Flags: postinstall nowait skipifsilent

; User data is outside {app}. No UninstallDelete entries for user data.

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
