; PhotoSeek installer (Inno Setup 6 or 7). Built by build.ps1:
;   ISCC /DAppVersion=1.0.0 installer\photoseek.iss
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "PhotoSeek"
#define AppExe "PhotoSeek.exe"

[Setup]
AppId={{8B1F6C0E-5D0B-4A57-9E55-3C1B7A1F2D41}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppName}
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName} Setup
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
; installs for the current user: no administrator rights needed
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
WizardStyle=modern
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
OutputDir=..\dist
OutputBaseFilename=PhotoSeek-Setup-{#AppVersion}
CloseApplications=yes
RestartApplications=no
; setup and uninstall ask to close PhotoSeek first if it is open
AppMutex=PhotoSeekAppMutex

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\build\dist\PhotoSeek\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; shortcut location used up to version 1.1
Type: files; Name: "{autoprograms}\{#AppName}.lnk"

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent

[Code]
// On uninstall, offer to remove the downloaded AI components and saved searches too.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\PhotoSeek');
    if DirExists(DataDir) and not UninstallSilent then
      if MsgBox('Also remove the downloaded AI components (several GB), your settings and saved searches?'
                + #13#10#13#10 + 'Your photos are never touched.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;
