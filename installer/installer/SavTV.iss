; Sav TV — installeur Windows (Inno Setup 6). Compilé par build.py : ISCC /DAppVer=x.y.z /DStage=<build\stage> /DJellyfin=<dossier jellyfin>
#ifndef AppVer
  #define AppVer "1.0.0"
#endif
#ifndef Stage
  #define Stage "..\build\stage"
#endif
#ifndef Jellyfin
  #define Jellyfin "..\cache\jellyfin"
#endif

[Setup]
AppId={{7E4B2C61-3A9D-4F1E-B8C5-5A7D0E2F91C3}
AppName=Sav TV
AppVersion={#AppVer}
AppVerName=Sav TV {#AppVer}
AppPublisher=Sav TV
AppComments=La télé pour tous : chaînes, YouTube, Twitch et vos vidéos, servis par ce PC.
DefaultDirName={autopf}\Sav TV
DefaultGroupName=Sav TV
DisableProgramGroupPage=yes
DisableDirPage=auto
OutputBaseFilename=SavTV-Setup-{#AppVer}
SetupIconFile=savtv.ico
UninstallDisplayIcon={app}\savtv.ico
UninstallDisplayName=Sav TV
WizardStyle=modern
WizardImageFile=wizard_side.bmp
WizardSmallImageFile=wizard_small.bmp
Compression=lzma2/max
LZMADictionarySize=32768
SolidCompression=yes
LZMAUseSeparateProcess=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.14393
PrivilegesRequired=admin
ShowLanguageDialog=no
CloseApplications=no
RestartApplications=no
SetupLogging=yes
VersionInfoVersion={#AppVer}
VersionInfoProductName=Sav TV
VersionInfoDescription=Installation de Sav TV

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[CustomMessages]
fr.Desktop=Créer un raccourci « Sav TV » sur le bureau
fr.OpenNow=Ouvrir Sav TV maintenant
fr.Services=Démarrage du serveur Sav TV…
fr.Firewall=Ouverture du pare-feu pour la télé…

[Tasks]
Name: "desktopicon"; Description: "{cm:Desktop}"; GroupDescription: "Raccourcis :"

[Dirs]
Name: "{commonappdata}\SavTV"
Name: "{commonappdata}\SavTV\logs"
Name: "{commonappdata}\SavTV\jellyfin\data\config"

[InstallDelete]
; le code se remplace entièrement à chaque version (les données et réglages restent)
Type: filesandordirs; Name: "{commonappdata}\SavTV\tv-iptv"
Type: filesandordirs; Name: "{commonappdata}\SavTV\pc"
Type: files; Name: "{commonappdata}\SavTV\tv-relais\*.py"
Type: filesandordirs; Name: "{commonappdata}\SavTV\tv-relais\__pycache__"
Type: filesandordirs; Name: "{app}\python\Lib\site-packages"

[Files]
Source: "{#Stage}\runtime\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Jellyfin}\*"; DestDir: "{app}\jellyfin"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Stage}\data\pc\*"; DestDir: "{commonappdata}\SavTV\pc"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Stage}\data\tv-relais\*"; DestDir: "{commonappdata}\SavTV\tv-relais"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Stage}\data\tv-iptv\*"; DestDir: "{commonappdata}\SavTV\tv-iptv"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Stage}\seed\tv-relais\*"; DestDir: "{commonappdata}\SavTV\tv-relais"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\service\network.xml"; DestDir: "{commonappdata}\SavTV\jellyfin\data\config"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{autoprograms}\Sav TV"; Filename: "{app}\python\pythonw.exe"; Parameters: """{commonappdata}\SavTV\pc\savtv_window.py"""; WorkingDir: "{app}"; IconFilename: "{app}\savtv.ico"; Comment: "Réglages de Sav TV (vidéos, télés, comptes)"
Name: "{autodesktop}\Sav TV"; Filename: "{app}\python\pythonw.exe"; Parameters: """{commonappdata}\SavTV\pc\savtv_window.py"""; WorkingDir: "{app}"; IconFilename: "{app}\savtv.ico"; Comment: "Réglages de Sav TV (vidéos, télés, comptes)"; Tasks: desktopicon

[Run]
; données : SYSTEM et Administrateurs en écriture, Utilisateurs en lecture seule (le service exécute ce code)
Filename: "{sys}\icacls.exe"; Parameters: """{commonappdata}\SavTV"" /inheritance:r /grant:r *S-1-5-18:(OI)(CI)F *S-1-5-32-544:(OI)(CI)F *S-1-5-32-545:(OI)(CI)RX /C /Q"; Flags: runhidden waituntilterminated; StatusMsg: "{cm:Services}"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Sav TV - tele"""; Flags: runhidden waituntilterminated; StatusMsg: "{cm:Firewall}"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Sav TV - decouverte"""; Flags: runhidden waituntilterminated
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Sav TV - tele"" dir=in action=allow protocol=TCP localport=8899 remoteip=localsubnet profile=any program=""{app}\python\python.exe"" description=""Sav TV : la tele charge l'appli et les videos depuis ce PC"""; Flags: runhidden waituntilterminated
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Sav TV - decouverte"" dir=in action=allow protocol=UDP localport=5353,1900 remoteip=localsubnet profile=any program=""{app}\python\python.exe"" description=""Sav TV : la tele trouve ce PC (savtv.local)"""; Flags: runhidden waituntilterminated
Filename: "{app}\service\SavTVJellyfin.exe"; Parameters: "install"; Flags: runhidden waituntilterminated; StatusMsg: "{cm:Services}"
Filename: "{app}\service\SavTV.exe"; Parameters: "install"; Flags: runhidden waituntilterminated
Filename: "{sys}\sc.exe"; Parameters: "failure SavTV reset= 3600 actions= restart/5000/restart/15000/restart/60000"; Flags: runhidden waituntilterminated
Filename: "{sys}\sc.exe"; Parameters: "failure SavTVJellyfin reset= 3600 actions= restart/10000/restart/30000/restart/120000"; Flags: runhidden waituntilterminated
Filename: "{app}\service\SavTVJellyfin.exe"; Parameters: "start"; Flags: runhidden waituntilterminated
Filename: "{app}\service\SavTV.exe"; Parameters: "start"; Flags: runhidden waituntilterminated
Filename: "{app}\python\pythonw.exe"; Parameters: """{commonappdata}\SavTV\pc\savtv_window.py"""; WorkingDir: "{app}"; Description: "{cm:OpenNow}"; Flags: postinstall nowait skipifsilent runasoriginaluser

[UninstallRun]
Filename: "{app}\service\SavTV.exe"; Parameters: "stop"; Flags: runhidden waituntilterminated; RunOnceId: "StopSavTV"
Filename: "{app}\service\SavTV.exe"; Parameters: "uninstall"; Flags: runhidden waituntilterminated; RunOnceId: "DelSavTV"
Filename: "{app}\service\SavTVJellyfin.exe"; Parameters: "stop"; Flags: runhidden waituntilterminated; RunOnceId: "StopJf"
Filename: "{app}\service\SavTVJellyfin.exe"; Parameters: "uninstall"; Flags: runhidden waituntilterminated; RunOnceId: "DelJf"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Sav TV - tele"""; Flags: runhidden waituntilterminated; RunOnceId: "FwTele"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Sav TV - decouverte"""; Flags: runhidden waituntilterminated; RunOnceId: "FwDisc"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\service"
Type: dirifempty; Name: "{app}"

[Code]
function StopService(const Exe: String): Boolean;
var Code: Integer;
begin
  Result := True;
  if FileExists(Exe) then
    Exec(Exe, 'stop', '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  { mise à jour : arrêter les services avant de remplacer les fichiers }
  StopService(ExpandConstant('{app}\service\SavTV.exe'));
  StopService(ExpandConstant('{app}\service\SavTVJellyfin.exe'));
  Result := '';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var Keep: Boolean;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    Keep := False;
    if not UninstallSilent then
      Keep := MsgBox('Garder les réglages de Sav TV (dossiers de vidéos, comptes, bibliothèque) pour une future réinstallation ?' + #13#10 + #13#10 +
                     'Vos fichiers vidéo ne sont jamais supprimés.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
    if not Keep then
      DelTree(ExpandConstant('{commonappdata}\SavTV'), True, True, True);
  end;
end;
