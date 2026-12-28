[Setup]
AppId=Rysaber.AuraLink
AppName=Auralink
AppVersion=0.1.0
AppPublisher=Rysaber
DefaultDirName={localappdata}\Programs\Auralink
PrivilegesRequired=lowest
OutputDir=installer
OutputBaseFilename=Auralink-Setup
UninstallDisplayIcon={app}\Auralink.exe
WizardStyle=modern
SetupIconFile=auralink-setup.ico

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; Flags: unchecked

[Files]
Source: "dist\Auralink\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Auralink"; Filename: "{app}\Auralink.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Auralink"; Filename: "{app}\Auralink.exe"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{userdesktop}\Desinstalar Auralink"; Filename: "{uninstallexe}"
[Run]
Filename: "{app}\Auralink.exe"; Description: "Abrir Auralink"; Flags: nowait postinstall skipifsilent