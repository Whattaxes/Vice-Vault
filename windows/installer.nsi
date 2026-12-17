; Vice Vault for Windows - installer (NSIS). A modified version of Save Garage by NotHGM (GNU GPL v3).
Unicode true
SetCompressor /SOLID lzma
!include "MUI2.nsh"
!include "FileFunc.nsh"

!define APPNAME "Vice Vault"
!define VERSION "0.2.4"
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\ViceVault"

Name "${APPNAME}"
OutFile "ViceVault-Setup-${VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\Vice Vault"
InstallDirRegKey HKCU "Software\ViceVault" "InstallDir"
RequestExecutionLevel user
BrandingText "Vice Vault ${VERSION} - based on Save Garage by NotHGM"
VIProductVersion "0.2.4.0"
VIAddVersionKey "ProductName" "Vice Vault"
VIAddVersionKey "FileDescription" "Vice Vault setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "GNU GPL v3. A modified version of Save Garage by NotHGM."

!define MUI_ICON "icon.ico"
!define MUI_UNICON "icon.ico"
!define MUI_WELCOMEPAGE_TITLE "Vice Vault ${VERSION}"
!define MUI_WELCOMEPAGE_TEXT "Vice Vault is a GTA VI save editor built for Xbox, with a neon arcade look.$\r$\n$\r$\nIt is a modified version of Save Garage by NotHGM, not the official Save Garage, and NotHGM doesn't support it. Please don't report Vice Vault problems to Save Garage.$\r$\n$\r$\nIt installs for you only (no administrator needed)."
!define MUI_FINISHPAGE_RUN "$INSTDIR\ViceVault.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open Vice Vault"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "stage\app\LICENSE"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Var IsUpdate

Function .onInit
  ; /UPDATE: Vice Vault's own update (vvupdate.py) ran this, silently: wait for Vice Vault to close (up to 60 s)
  StrCpy $IsUpdate 0
  ${GetParameters} $R0
  ${GetOptions} $R0 "/UPDATE" $R1
  IfErrors 0 isupdate
  ; a normal install: Vice Vault must be closed first, or its files can't be replaced
  check:
    System::Call 'kernel32::OpenMutexW(i 0x00100000, i 0, w "Local\ViceVaultApp") p .r3'
    IntCmp $3 0 done
    System::Call 'kernel32::CloseHandle(p r3)'
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Vice Vault is open. Close its window, then press Retry." /SD IDCANCEL IDRETRY check
    Abort
  isupdate:
  StrCpy $IsUpdate 1
  StrCpy $R2 0
  wait:
    System::Call 'kernel32::OpenMutexW(i 0x00100000, i 0, w "Local\ViceVaultApp") p .r3'
    IntCmp $3 0 done
    System::Call 'kernel32::CloseHandle(p r3)'
    Sleep 500
    IntOp $R2 $R2 + 1
    IntCmp $R2 120 done wait done
  done:
FunctionEnd

Section "Vice Vault"
  ; an older copy's program files go first (the user's saves and settings in %LOCALAPPDATA%\ViceVault stay)
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\runtime"
  SetOutPath "$INSTDIR"
  File /r "stage\*.*"
  WriteUninstaller "$INSTDIR\Uninstall Vice Vault.exe"
  CreateDirectory "$SMPROGRAMS\Vice Vault"
  CreateShortcut "$SMPROGRAMS\Vice Vault\Vice Vault.lnk" "$INSTDIR\ViceVault.exe" "" "$INSTDIR\ViceVault.exe" 0
  CreateShortcut "$SMPROGRAMS\Vice Vault\Vice Vault (phone mode).lnk" "$INSTDIR\ViceVault.exe" "--phone" "$INSTDIR\ViceVault.exe" 0 SW_SHOWNORMAL "" "Use Vice Vault from your phone on the same Wi-Fi"
  CreateShortcut "$SMPROGRAMS\Vice Vault\Uninstall Vice Vault.lnk" "$INSTDIR\Uninstall Vice Vault.exe"
  CreateShortcut "$DESKTOP\Vice Vault.lnk" "$INSTDIR\ViceVault.exe" "" "$INSTDIR\ViceVault.exe" 0
  WriteRegStr HKCU "Software\ViceVault" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "DisplayName" "Vice Vault"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNKEY}" "Publisher" "Vice Vault (based on Save Garage by NotHGM)"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\ViceVault.exe"
  WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Uninstall Vice Vault.exe"'
  WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
  ; an update opens the new version again
  StrCmp $IsUpdate 1 0 +2
    Exec '"$INSTDIR\ViceVault.exe"'
SectionEnd

Section "Uninstall"
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\runtime"
  RMDir /r "$INSTDIR\source"
  Delete "$INSTDIR\ViceVault.exe"
  Delete "$INSTDIR\THIRD-PARTY.txt"
  Delete "$INSTDIR\Uninstall Vice Vault.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\Vice Vault\*.lnk"
  RMDir "$SMPROGRAMS\Vice Vault"
  Delete "$DESKTOP\Vice Vault.lnk"
  DeleteRegKey HKCU "${UNKEY}"
  DeleteRegKey HKCU "Software\ViceVault"
  MessageBox MB_YESNO "Also delete your Vice Vault data (downloaded saves, backups, edits and your Xbox sign-in) in $LOCALAPPDATA\ViceVault?" /SD IDNO IDNO keep
    RMDir /r "$LOCALAPPDATA\ViceVault"
    RMDir /r "$LOCALAPPDATA\ViceVault-Window"
  keep:
SectionEnd
