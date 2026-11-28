#define MyAppName "WinTranslator"
#ifndef MyAppVersion
  #define MyAppVersion "1.1.4"
#endif
#define MyAppPublisher "WinTranslator"
#define MyAppExeName "WinTranslator.exe"

[Setup]
AppId={{8D6E7B42-2E6F-4C6B-9E88-7C52B5A7A310}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=WinTranslatorSetup
SetupIconFile=..\assets\WinTranslator.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\WinTranslator\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Удалить {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall

[Code]
function ClearEnvVar(lpName: string; lpValue: Integer): BOOL;
  external 'SetEnvironmentVariableW@kernel32.dll stdcall';

function InitializeSetup(): Boolean;
begin
  // Prevent PyInstaller --onefile env vars from leaking into restarted app
  ClearEnvVar('_MEIPASS', 0);
  ClearEnvVar('_MEIPASS2', 0);
  ClearEnvVar('_PYI_APPLICATION_HOME_DIR', 0);
  ClearEnvVar('_PYI_ARCHIVE_FILE', 0);
  ClearEnvVar('_PYI_PARENT_PROCESS_LEVEL', 0);
  ClearEnvVar('_PYI_SPLASH_IPC', 0);
  Result := True;
end;
