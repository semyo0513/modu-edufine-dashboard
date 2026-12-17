; ============================================================
; 모두의 에듀파인 & 나이스 스마트 대시보드 - Inno Setup 인스톨러 스크립트
; 코드 도용 방지 (C/C++ 네이티브 바이너리 배포) 및 보안 격리 완료
; ============================================================

#define MyAppName "모두의에듀파인_스마트대시보드"
#define MyAppVersion "3.5.0"
#define MyAppPublisher "창순기획 Co."
#define MyAppURL "https://github.com"
#define MyAppExeName "모두의에듀파인_스마트대시보드.exe"

[Setup]
; 프로그램 고유 식별자 (GUID)
AppId={{D37E84B1-6F82-4E89-B2C1-8B1E9A4F2C99}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DisableProgramGroupPage=yes
; 배포 파일 저장 경로 및 파일명
OutputDir=.\installer_dist
OutputBaseFilename=Setup_모두의에듀파인_스마트대시보드_v{#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; 컴파일된 메인 실행 바이너리 (C/C++ 기계어 또는 PyInstaller 단일 바이너리)
Source: "..\모두의에듀파인_스마트대시보드.exe"; DestDir: "{app}"; Flags: ignoreversion

; 내부 웹앱 리소스 번들 (로그인 불필요, 독립 내장)
Source: "templates\*"; DestDir: "{app}\templates"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "automation_scripts\*"; DestDir: "{app}\automation_scripts"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "webview_lib\*"; DestDir: "{app}\webview_lib"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
