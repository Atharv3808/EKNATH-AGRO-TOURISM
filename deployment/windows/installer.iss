; Inno Setup Script for Eknath Agro Tourism Windows Desktop Application
#define MyAppName "Eknath Agro Tourism"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Eknath Agro Tourism, Lonand"
#define MyAppExeName "Eknath Agro Tourism.exe"

[Setup]
AppId={{8F2A91E4-6B3C-4E7D-9A1F-2E4D8C1B5A90}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=..\..\dist
OutputBaseFilename=Eknath Agro Tourism Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "pgsetup"; Description: "Run PostgreSQL database initialization wizard after install"; GroupDescription: "Database Setup"

[Files]
Source: "..\..\dist\Eknath Agro Tourism\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "setup_postgres.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "backup_restore.py"; DestDir: "{app}"; Flags: ignoreversion

[Dirs]
; Persistent user data outside Program Files (preserved on upgrade and uninstall)
Name: "{commonappdata}\EknathAgroTourism"; Permissions: users-modify; Flags: uninsneveruninstall
Name: "{commonappdata}\EknathAgroTourism\config"; Permissions: users-modify; Flags: uninsneveruninstall
Name: "{commonappdata}\EknathAgroTourism\logs"; Permissions: users-modify; Flags: uninsneveruninstall
Name: "{commonappdata}\EknathAgroTourism\media"; Permissions: users-modify; Flags: uninsneveruninstall
Name: "{commonappdata}\EknathAgroTourism\media\logos"; Permissions: users-modify; Flags: uninsneveruninstall
Name: "{commonappdata}\EknathAgroTourism\media\services"; Permissions: users-modify; Flags: uninsneveruninstall
Name: "{commonappdata}\EknathAgroTourism\media\invoices"; Permissions: users-modify; Flags: uninsneveruninstall
Name: "{commonappdata}\EknathAgroTourism\backups"; Permissions: users-modify; Flags: uninsneveruninstall
Name: "{commonappdata}\EknathAgroTourism\temp"; Permissions: users-modify; Flags: uninsneveruninstall

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "powershell.exe"; Parameters: "-ExecutionPolicy Bypass -File ""{app}\setup_postgres.ps1"""; WorkingDir: "{app}"; StatusMsg: "Checking PostgreSQL and initializing database..."; Tasks: pgsetup; Flags: waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
