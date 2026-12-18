Unicode true
RequestExecutionLevel user
SetCompressor zlib
!include "MUI2.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"
!define ARP "Software\Microsoft\Windows\CurrentVersion\Uninstall\GitGetIt"
!define PAYLOAD "${STAGE}\GitGetIt-windows-x64"
Name "GitGetIt"
OutFile "${STAGE}\GitGetIt-Setup-windows-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\GitGetIt"
VIProductVersion "${APPVERSION}.0"
VIAddVersionKey "ProductName" "GitGetIt"
VIAddVersionKey "FileDescription" "GitGetIt Setup for Windows x64"
VIAddVersionKey "FileVersion" "${APPVERSION}"
VIAddVersionKey "ProductVersion" "${APPVERSION}"
VIAddVersionKey "LegalCopyright" "GitGetIt contributors"

!define MUI_ICON "${PAYLOAD}\GitGetIt.ico"
!define MUI_UNICON "${PAYLOAD}\GitGetIt.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Install GitGetIt ${APPVERSION}"
!define MUI_WELCOMEPAGE_TEXT "Set up GitGetIt for your Windows account. The desktop app and Python runtime are included.$\r$\n$\r$\nClose any running copy of GitGetIt before continuing."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\GitGetIt.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "English"

Var portable
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "GitGetIt requires 64-bit Windows." /SD IDOK
    Abort
  ${EndIf}
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/PORTABLE" $1
  ${IfNot} ${Errors}
    StrCpy $portable 1
  ${Else}
    StrCpy $INSTDIR "$LOCALAPPDATA\Programs\GitGetIt"
  ${EndIf}
FunctionEnd

!macro CheckClosed
  IfFileExists "$INSTDIR\GitGetIt.exe" 0 closed
  ClearErrors
  FileOpen $0 "$INSTDIR\GitGetIt.exe" a
  IfErrors busy
  FileClose $0
  Goto closed
  busy:
    MessageBox MB_OK|MB_ICONSTOP "Close GitGetIt and try again." /SD IDOK
    Abort
  closed:
!macroend

Section "GitGetIt and runtime" Main
  SectionIn RO
  !insertmacro CheckClosed
  ClearErrors
  SetOutPath "$INSTDIR"
  SetOverwrite on
  File /r "${PAYLOAD}\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  IfErrors failed
  StrCmp $portable 1 done
  SetRegView 64
  CreateShortcut "$SMPROGRAMS\GitGetIt.lnk" "$INSTDIR\GitGetIt.exe" "" "$INSTDIR\GitGetIt.ico"
  WriteRegStr HKCU "${ARP}" "DisplayName" "GitGetIt"
  WriteRegStr HKCU "${ARP}" "DisplayVersion" "${APPVERSION}"
  WriteRegStr HKCU "${ARP}" "DisplayIcon" "$INSTDIR\GitGetIt.ico"
  WriteRegStr HKCU "${ARP}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${ARP}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${ARP}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${ARP}" "EstimatedSize" ${SIZEKB}
  WriteRegDWORD HKCU "${ARP}" "NoModify" 1
  WriteRegDWORD HKCU "${ARP}" "NoRepair" 1
  IfErrors failed done
  failed:
    MessageBox MB_OK|MB_ICONSTOP "Setup could not finish. Check available disk space and access to your user folders." /SD IDOK
    Abort
  done:
SectionEnd

Section /o "Desktop shortcut" Shortcut
  StrCmp $portable 1 skipDesktop
  ClearErrors
  CreateShortcut "$DESKTOP\GitGetIt.lnk" "$INSTDIR\GitGetIt.exe" "" "$INSTDIR\GitGetIt.ico"
  IfErrors skipDesktop
  WriteRegDWORD HKCU "${ARP}" "DesktopShortcut" 1
  skipDesktop:
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${Main} "Install to $INSTDIR and add GitGetIt to the Start menu."
  !insertmacro MUI_DESCRIPTION_TEXT ${Shortcut} "Add a GitGetIt shortcut to your desktop."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  !insertmacro CheckClosed
  SetRegView 64
  ReadRegStr $0 HKCU "${ARP}" "InstallLocation"
  ${If} $0 == $INSTDIR
    Delete "$SMPROGRAMS\GitGetIt.lnk"
    ReadRegDWORD $1 HKCU "${ARP}" "DesktopShortcut"
    ${If} $1 == 1
      Delete "$DESKTOP\GitGetIt.lnk"
    ${EndIf}
    DeleteRegKey HKCU "${ARP}"
  ${EndIf}
  !include "${STAGE}\remove.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
