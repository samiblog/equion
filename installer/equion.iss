; equion 설치 파일 (Inno Setup 6). installer/build.py 가 만든다:
;   ISCC /DAppVersion=0.10.0 /DSourceDir=dist\equion equion.iss
; 사용자별 설치(관리자 권한 없음). 설치 폴더 안의 Python 런타임 하나로 명령줄과 Lectern 의 작업 프로세스가 돈다 —
; bin\equion.exe 가 런타임의 python.exe 를 격리 모드(-I)로 띄워 PC 의 Python 설정을 읽지 않는다.
; 고를 수 있는 일 두 가지: 터미널의 PATH 에 bin 넣기(equion 명령), 옛 Lectern(0.131~0.137)에 등록(사이드바의 Equion 탭 — D70 F5, D77 부터는 기본으로 끔).
; 틀은 그만둔 Equion Desk 의 설치 파일(태그 desk-v0.2.0rc3 의 desk/build/equiondesk.iss)을 따랐다.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "dist\equion"
#endif

[Setup]
AppId={{B3E1A6C2-58D4-4F1B-9A27-6C0E4D9F2A71}
AppName=equion
AppVersion={#AppVersion}
AppVerName=equion {#AppVersion}
AppPublisher=equion
VersionInfoDescription=equion Setup
DefaultDirName={autopf}\equion
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=dist
OutputBaseFilename=equion-{#AppVersion}-setup
UninstallDisplayName=equion {#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ChangesEnvironment=yes
ShowLanguageDialog=auto
SetupLogging=yes

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
korean.PathTask=터미널에서 equion 명령을 쓰도록 PATH 에 넣기 (Claude Code 가 이 명령을 씁니다)
english.PathTask=Add equion to PATH so the terminal (and Claude Code) can run it
korean.LecternTask=옛 Lectern(0.131~0.137)에 등록 — 사이드바에 Equion 탭 (Lectern Studio 에는 필요 없습니다)
english.LecternTask=Register with an older Lectern (0.131-0.137) — an Equion tab in its sidebar (not needed for Lectern Studio)
korean.ExtraTasks=추가 작업:
english.ExtraTasks=Additional tasks:
korean.Registering=Lectern 에 등록하는 중…
english.Registering=Registering with Lectern…

[Tasks]
Name: "path"; Description: "{cm:PathTask}"; GroupDescription: "{cm:ExtraTasks}"
Name: "lectern"; Description: "{cm:LecternTask}"; GroupDescription: "{cm:ExtraTasks}"; Flags: unchecked

[InstallDelete]
; 새 판은 런타임째 바꾼다(제자리 갱신 없음) — 옛 판의 파일이 남아 섞이지 않게
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\bin"

[Files]
Source: "{#SourceDir}\runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#SourceDir}\bin\*"; DestDir: "{app}\bin"; Flags: ignoreversion
Source: "{#SourceDir}\runtime.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SourceDir}\LICENSE-launcher.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\THIRD-PARTY-NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion

[Run]
; Lectern 에 등록 — 등록하는 실행 파일은 bin\equion.exe 의 전체 경로
Filename: "{app}\bin\equion.exe"; Parameters: "lectern install"; WorkingDir: "{app}"; StatusMsg: "{cm:Registering}"; Flags: runhidden waituntilterminated; Tasks: lectern
; 고르지 않아도, 앞서 이 폴더의 equion 을 적어 둔 등록이 있으면 판만 맞춘다(없으면 아무것도 하지 않는다 — D78)
Filename: "{app}\bin\equion.exe"; Parameters: "lectern install --if-under ""{app}"""; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; Tasks: not lectern

[UninstallRun]
; 등록이 이 설치의 것일 때만 지운다 — 다른 곳에 설치한 equion 의 등록은 두고
Filename: "{app}\bin\equion.exe"; Parameters: "lectern uninstall --if-under ""{app}"""; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; RunOnceId: "LecternUninstall"

[UninstallDelete]
; 실행하며 생긴 바이트코드(__pycache__)까지 지운다
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\bin"

[Code]
const
  EnvKey = 'Environment';

function BinDir(): String;
begin
  Result := ExpandConstant('{app}\bin');
end;

{ PATH 에 이미 있는지 — 대소문자·끝의 \ 를 가리지 않고 }
function PathHas(Paths, Dir: String): Boolean;
begin
  Result := Pos(';' + Uppercase(RemoveBackslashUnlessRoot(Dir)) + ';', ';' + Uppercase(Paths) + ';') > 0;
end;

procedure AddToPath();
var
  Paths: String;
begin
  if not RegQueryStringValue(HKCU, EnvKey, 'Path', Paths) then
    Paths := '';
  if PathHas(Paths, BinDir()) then
    exit;
  if (Paths <> '') and (Copy(Paths, Length(Paths), 1) <> ';') then
    Paths := Paths + ';';
  RegWriteExpandStringValue(HKCU, EnvKey, 'Path', Paths + BinDir());
end;

procedure RemoveFromPath();
var
  Paths, Dir: String;
  P: Integer;
begin
  if not RegQueryStringValue(HKCU, EnvKey, 'Path', Paths) then
    exit;
  Dir := RemoveBackslashUnlessRoot(BinDir());
  Paths := ';' + Paths + ';';
  P := Pos(';' + Uppercase(Dir) + ';', Uppercase(Paths));
  if P = 0 then
    exit;
  Delete(Paths, P, Length(Dir) + 1);
  Paths := Copy(Paths, 2, Length(Paths) - 2);
  RegWriteExpandStringValue(HKCU, EnvKey, 'Path', Paths);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('path') then
    AddToPath();
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    RemoveFromPath();
end;
