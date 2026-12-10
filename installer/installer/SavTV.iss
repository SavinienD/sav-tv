; Sav TV — installeur Windows (Inno Setup 6). Compilé par build.py : ISCC /DAppVer=x.y.z /DStage=<build\stage> /DJellyfin=<dossier jellyfin> /DBrand=<build\stage\brand> [/DTestMode=1]
#ifndef AppVer
  #define AppVer "1.0.0"
#endif
#ifndef Stage
  #define Stage "..\build\stage"
#endif
#ifndef Jellyfin
  #define Jellyfin "..\cache\jellyfin"
#endif
#ifndef Brand
  #define Brand "."
#endif
#ifdef TestMode
  ; variante de test : sans droits admin, sans services ni pare-feu, dans %LOCALAPPDATA%\SavTVTest
  #define DataDir "{localappdata}\SavTVTest\data"
#else
  #define DataDir "{commonappdata}\SavTV"
#endif

[Setup]
#ifdef TestMode
AppId={{7E4B2C61-3A9D-4F1E-B8C5-5A7D0E2F9999}
AppName=Sav TV (test)
DefaultDirName={localappdata}\SavTVTest\app
PrivilegesRequired=lowest
OutputBaseFilename=SavTV-Setup-{#AppVer}-test
Compression=lzma2/fast
#else
AppId={{7E4B2C61-3A9D-4F1E-B8C5-5A7D0E2F91C3}
AppName=Sav TV
DefaultDirName={autopf}\Sav TV
PrivilegesRequired=admin
OutputBaseFilename=SavTV-Setup-{#AppVer}
Compression=lzma2/max
LZMADictionarySize=32768
#endif
AppVersion={#AppVer}
AppVerName=Sav TV {#AppVer}
AppPublisher=Sav TV
AppComments=La télé pour tous : chaînes, YouTube, Twitch et vos vidéos, servis par ce PC.
DefaultGroupName=Sav TV
DisableProgramGroupPage=yes
DisableDirPage=auto
SetupIconFile={#Brand}\savtv.ico
UninstallDisplayIcon={app}\savtv.ico
UninstallDisplayName=Sav TV
WizardStyle=modern
WizardImageFile={#Brand}\wizard_side.bmp
WizardSmallImageFile={#Brand}\wizard_small.bmp
SolidCompression=yes
LZMAUseSeparateProcess=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.14393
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

#ifndef TestMode
[Tasks]
Name: "desktopicon"; Description: "{cm:Desktop}"; GroupDescription: "Raccourcis :"
#endif

[Dirs]
Name: "{#DataDir}"
Name: "{#DataDir}\logs"
Name: "{#DataDir}\jellyfin\data\config"

[InstallDelete]
; le code se remplace entièrement à chaque version (les données, réglages, comptes et certificats des télés restent)
Type: filesandordirs; Name: "{#DataDir}\tv-iptv"
Type: filesandordirs; Name: "{#DataDir}\pc"
Type: files; Name: "{#DataDir}\tv-relais\*.py"
Type: filesandordirs; Name: "{#DataDir}\tv-relais\__pycache__"
Type: files; Name: "{#DataDir}\apk\*.apk"
Type: filesandordirs; Name: "{app}\python\Lib\site-packages"

[Files]
Source: "{#Stage}\runtime\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Jellyfin}\*"; DestDir: "{app}\jellyfin"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Stage}\data\*"; DestDir: "{#DataDir}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Stage}\seed\tv-relais\*"; DestDir: "{#DataDir}\tv-relais"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\service\network.xml"; DestDir: "{#DataDir}\jellyfin\data\config"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
#ifdef TestMode
Name: "{autoprograms}\Sav TV — Films & séries (test)"; Filename: "{app}\python\pythonw.exe"; Parameters: """{#DataDir}\pc\films\films_pc.py"""; WorkingDir: "{#DataDir}\pc\films"; IconFilename: "{#DataDir}\pc\films\savtv_films.ico"
Name: "{autoprograms}\Sav TV (test)"; Filename: "{app}\python\pythonw.exe"; Parameters: """{#DataDir}\pc\savtv_window.py"""; WorkingDir: "{app}"; IconFilename: "{app}\savtv.ico"
#else
Name: "{autoprograms}\Sav TV"; Filename: "{app}\python\pythonw.exe"; Parameters: """{#DataDir}\pc\savtv_window.py"""; WorkingDir: "{app}"; IconFilename: "{app}\savtv.ico"; Comment: "Réglages de Sav TV (vidéos, télés, comptes)"
Name: "{autoprograms}\Sav TV — Films & séries"; Filename: "{app}\python\pythonw.exe"; Parameters: """{#DataDir}\pc\films\films_pc.py"""; WorkingDir: "{#DataDir}\pc\films"; IconFilename: "{#DataDir}\pc\films\savtv_films.ico"; Comment: "Choisir des films et séries et les mettre sur la télé"
Name: "{autodesktop}\Sav TV — Films & séries"; Filename: "{app}\python\pythonw.exe"; Parameters: """{#DataDir}\pc\films\films_pc.py"""; WorkingDir: "{#DataDir}\pc\films"; IconFilename: "{#DataDir}\pc\films\savtv_films.ico"; Comment: "Choisir des films et séries et les mettre sur la télé"; Tasks: desktopicon
Name: "{autoprograms}\Guide Sav TV (à imprimer)"; Filename: "{#DataDir}\pc\admin\guide.pdf"; Comment: "Le guide en une page de la télécommande Sav TV"
Name: "{autodesktop}\Sav TV"; Filename: "{app}\python\pythonw.exe"; Parameters: """{#DataDir}\pc\savtv_window.py"""; WorkingDir: "{app}"; IconFilename: "{app}\savtv.ico"; Comment: "Réglages de Sav TV (vidéos, télés, comptes)"; Tasks: desktopicon
#endif

[Run]
; Python embarqué : le dossier pc\ (savtv_update, extensions) est importable partout (python -m savtv_update)
Filename: "{cmd}"; Parameters: "/d /c echo {#DataDir}\pc> ""{app}\python\Lib\site-packages\savtv_pc.pth"""; Flags: runhidden waituntilterminated
; logo perso : dossier branding_local posé à côté de l'installeur (ou déjà dans les données) recopié par-dessus le logo neutre
Filename: "{cmd}"; Parameters: "/d /c if exist ""{src}\branding_local\"" xcopy ""{src}\branding_local"" ""{#DataDir}\branding_local\"" /E /I /Y /Q"; Flags: runhidden waituntilterminated
Filename: "{cmd}"; Parameters: "/d /c if exist ""{#DataDir}\branding_local\"" xcopy ""{#DataDir}\branding_local\*"" ""{#DataDir}\"" /E /Y /Q /EXCLUDE:{#DataDir}\pc\branding_exclude.txt"; Flags: runhidden waituntilterminated
#ifndef TestMode
; données : SYSTEM et Administrateurs en écriture, Utilisateurs en lecture seule (le service exécute ce code) ; accounts\ et tvsetup\ ont leurs propres droits
Filename: "{sys}\icacls.exe"; Parameters: """{#DataDir}"" /inheritance:r /grant:r *S-1-5-18:(OI)(CI)F *S-1-5-32-544:(OI)(CI)F *S-1-5-32-545:(OI)(CI)RX /C /Q"; Flags: runhidden waituntilterminated; StatusMsg: "{cm:Services}"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Sav TV - tele"""; Flags: runhidden waituntilterminated; StatusMsg: "{cm:Firewall}"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Sav TV - decouverte"""; Flags: runhidden waituntilterminated
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Sav TV - adb"""; Flags: runhidden waituntilterminated
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Sav TV - tele"" dir=in action=allow protocol=TCP localport=8899 remoteip=localsubnet profile=any program=""{app}\python\python.exe"" description=""Sav TV : la tele charge l'appli et les videos depuis ce PC"""; Flags: runhidden waituntilterminated
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Sav TV - decouverte"" dir=in action=allow protocol=UDP localport=5353,1900 remoteip=localsubnet profile=any program=""{app}\python\python.exe"" description=""Sav TV : la tele trouve ce PC (savtv.local)"""; Flags: runhidden waituntilterminated
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Sav TV - adb"" dir=in action=allow protocol=any remoteip=localsubnet profile=any program=""{#DataDir}\pc\tools\adb\adb.exe"" description=""Sav TV : installation sur les teles Android / Google TV"""; Flags: runhidden waituntilterminated
Filename: "{app}\service\SavTVJellyfin.exe"; Parameters: "install"; Flags: runhidden waituntilterminated; StatusMsg: "{cm:Services}"
Filename: "{app}\service\SavTV.exe"; Parameters: "install"; Flags: runhidden waituntilterminated
Filename: "{sys}\sc.exe"; Parameters: "failure SavTV reset= 3600 actions= restart/5000/restart/15000/restart/60000"; Flags: runhidden waituntilterminated
Filename: "{sys}\sc.exe"; Parameters: "failure SavTVJellyfin reset= 3600 actions= restart/10000/restart/30000/restart/120000"; Flags: runhidden waituntilterminated
Filename: "{app}\service\SavTVJellyfin.exe"; Parameters: "start"; Flags: runhidden waituntilterminated
Filename: "{app}\service\SavTV.exe"; Parameters: "start"; Flags: runhidden waituntilterminated
; vérification quotidienne des mises à jour (tâche planifiée SYSTEM « SavTV-maj-auto », savtv_update)
Filename: "{app}\python\python.exe"; Parameters: "-X utf8 -m savtv_update tache --data ""{#DataDir}"" --home ""{app}"""; WorkingDir: "{#DataDir}\pc"; Flags: runhidden waituntilterminated
Filename: "{app}\python\pythonw.exe"; Parameters: """{#DataDir}\pc\savtv_window.py"""; WorkingDir: "{app}"; Description: "{cm:OpenNow}"; Flags: postinstall nowait skipifsilent runasoriginaluser
#endif

#ifndef TestMode
[UninstallRun]
Filename: "{sys}\schtasks.exe"; Parameters: "/Delete /F /TN SavTV-maj-auto"; Flags: runhidden waituntilterminated; RunOnceId: "TaskAuto"
Filename: "{sys}\schtasks.exe"; Parameters: "/Delete /F /TN SavTV-maj"; Flags: runhidden waituntilterminated; RunOnceId: "TaskMaj"
Filename: "{app}\service\SavTV.exe"; Parameters: "stop"; Flags: runhidden waituntilterminated; RunOnceId: "StopSavTV"
Filename: "{app}\service\SavTV.exe"; Parameters: "uninstall"; Flags: runhidden waituntilterminated; RunOnceId: "DelSavTV"
Filename: "{app}\service\SavTVJellyfin.exe"; Parameters: "stop"; Flags: runhidden waituntilterminated; RunOnceId: "StopJf"
Filename: "{app}\service\SavTVJellyfin.exe"; Parameters: "uninstall"; Flags: runhidden waituntilterminated; RunOnceId: "DelJf"
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM adb.exe"; Flags: runhidden waituntilterminated; RunOnceId: "KillAdb"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Sav TV - tele"""; Flags: runhidden waituntilterminated; RunOnceId: "FwTele"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Sav TV - decouverte"""; Flags: runhidden waituntilterminated; RunOnceId: "FwDisc"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Sav TV - adb"""; Flags: runhidden waituntilterminated; RunOnceId: "FwAdb"
#endif

[UninstallDelete]
Type: files; Name: "{app}\python\Lib\site-packages\savtv_pc.pth"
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

{ Désinstallation sans garder les réglages : tout est supprimé SAUF tvsetup\ (certificats des télés Samsung :
  sans eux, réinstaller Sav TV sur la télé oblige à la désinstaller d'abord). Les vidéos ne sont jamais touchées. }
procedure CleanData(const Dir: String);
var FR: TFindRec;
begin
  if FindFirst(Dir + '\*', FR) then
  try
    repeat
      if (FR.Name <> '.') and (FR.Name <> '..') and (CompareText(FR.Name, 'tvsetup') <> 0) then
      begin
        if FR.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0 then
          DelTree(Dir + '\' + FR.Name, True, True, True)
        else
          DeleteFile(Dir + '\' + FR.Name);
      end;
    until not FindNext(FR);
  finally
    FindClose(FR);
  end;
  RemoveDir(Dir);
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
      CleanData(ExpandConstant('{#DataDir}'));
  end;
end;
