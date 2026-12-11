; Inno Setup script for Aqua Rivals 3D.
;
; Compile with:
;   "C:\Users\<you>\AppData\Local\Programs\Inno Setup 6\ISCC.exe" installer.iss
;
; Produces dist\Aqua Rivals 3D Setup.exe, a single self-contained installer
; carrying Python, Panda3D and every asset.  Installs per-user into
; %LOCALAPPDATA% so no administrator rights and no UAC prompt are needed.

#define AppName "Aqua Rivals 3D"
#define AppVersion "2.0.0"
#define AppExe "AquaRivals3D.exe"

[Setup]
AppId={{8F3C2A74-5B1E-4D62-9C0F-7A21E4D8B3C6}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Aqua Rivals
AppComments=Self-contained: Python and Panda3D are included, no internet connection is required.
DefaultDirName={localappdata}\AquaRivals3D
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=dist
OutputBaseFilename=Aqua Rivals 3D Setup
SetupIconFile=assets\brand\aqua.ico
WizardImageFile=assets\brand\wizard_image.bmp
WizardSmallImageFile=assets\brand\wizard_small.bmp
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName={#AppName}
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
VersionInfoDescription={#AppName} installer

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\AquaRivals3D\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
; Launch only for an interactive install.  A silent/unattended install must
; not start the game, or it holds its own DLLs open and a later uninstall
; leaves a partial folder behind.
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall; Check: not WizardSilent

[UninstallDelete]
; Everything the game writes at runtime lives inside the install folder, so a
; clean removal has to take it too - otherwise uninstall leaves an orphan
; folder holding a single save file.
Type: filesandordirs; Name: "{app}\generated"
Type: files; Name: "{app}\save_data.json"
Type: files; Name: "{app}\save_data.json.bak"
Type: files; Name: "{app}\crash.log"

[Code]
// The installer carries its own Python and Panda3D runtime, so the only things
// that can realistically break an install are running out of disk space or the
// game already running (it holds its own DLLs open, which leaves a half-deleted
// folder behind on uninstall). Both are checked before any file is copied.

const
  MinFreeMB = 300;

function CloseRunningGame: Boolean;
var
  ResultCode: Integer;
begin
  // taskkill is both the test and the fix: it returns 128 when no instance is
  // running, and otherwise closes the game, which is what stops its DLLs from
  // being locked while files are copied over. Detection via tasklist piping
  // proved unreliable from inside Setup.
  Result := Exec('taskkill.exe', '/F /IM AquaRivals3D.exe',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0);
  if Result then
    Sleep(1500);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  FreeBytes, TotalBytes: Int64;
  Drive: String;
begin
  Result := '';

  Drive := ExtractFileDrive(ExpandConstant('{app}'));
  if GetSpaceOnDisk64(Drive, FreeBytes, TotalBytes) then
    if FreeBytes < Int64(MinFreeMB) * 1024 * 1024 then
    begin
      Result := 'There is not enough free space on ' + Drive + ' to install ' +
                '{#AppName}.' + #13#10#13#10 +
                'About 200 MB is required; only ' +
                IntToStr(FreeBytes div (1024 * 1024)) + ' MB is available.';
      Exit;
    end;

  if CloseRunningGame then
    Log('Closed a running instance of {#AppName} before installing.');
end;
