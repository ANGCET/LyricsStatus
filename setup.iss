#ifndef AppVersion
#error Supply /DAppVersion from release.py
#endif
#ifndef ReleaseDir
#define ReleaseDir "dist"
#endif
[Setup]
AppId=LyricsStatus.8B396DA9
AppName=Lyrics Status
AppPublisher=multiverse_labyrinth
AppCopyright=Copyright (c) 2026 multiverse_labyrinth
AppVersion={#AppVersion}
VersionInfoVersion={#AppVersion}.0
AppVerName=Lyrics Status {#AppVersion}
DefaultDirName={localappdata}\Programs\Lyrics Status
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
DisableProgramGroupPage=yes
AllowNoIcons=yes
OutputDir={#ReleaseDir}
OutputBaseFilename=LyricsStatus-Setup-{#AppVersion}
SetupIconFile=LyricsStatus.ico
UninstallDisplayIcon={app}\LyricsStatus.exe
WizardStyle=modern
Compression=lzma2/fast
CloseApplications=no
RestartApplications=no
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
[Files]
Source: "{#ReleaseDir}\LyricsStatus.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{userprograms}\Lyrics Status"; Filename: "{app}\LyricsStatus.exe"
Name: "{userdesktop}\Lyrics Status"; Filename: "{app}\LyricsStatus.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\LyricsStatus.exe"; Description: "Launch Lyrics Status"; Flags: nowait postinstall skipifsilent
[Code]
procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Cmd: String;
  Key: String;
begin
  Key := 'Software\Microsoft\Windows\CurrentVersion\Run';
  if (Step = usUninstall) and RegQueryStringValue(HKCU, Key, 'LyricsStatus', Cmd) then
    if CompareText(Cmd, '"' + ExpandConstant('{app}\LyricsStatus.exe') + '" --minimized') = 0 then
      RegDeleteValue(HKCU, Key, 'LyricsStatus');
end;
