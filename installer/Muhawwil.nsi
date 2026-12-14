Unicode True
ManifestDPIAware True
SetCompressor /SOLID lzma
SetCompressorDictSize 64
RequestExecutionLevel user
!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!ifndef OUTPUT
  !define OUTPUT "..\Muhawwil-Setup-1.1.0-x64.exe"
!endif
!define APPKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Muhawwil"
!define WEBVIEW2 "Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
Name "مُحوّل 1.1.0"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\Muhawwil"
!ifndef EXTRACT_TEST
  InstallDirRegKey HKCU "${APPKEY}" "InstallLocation"
!endif
!define MUI_ICON "payload\public\Muhawwil.ico"
!define MUI_UNICON "payload\public\Muhawwil.ico"
!include "FileFunc.nsh"
Var Frontend
!macro Report Value
  ${If} $Frontend == 1
    WriteINIStr "$EXEDIR\install-progress.ini" "Install" "Progress" "${Value}"
  ${EndIf}
!macroend
VIProductVersion "1.1.0.0"
VIAddVersionKey /LANG=1033 "ProductName" "Muhawwil"
VIAddVersionKey /LANG=1033 "FileDescription" "Muhawwil Setup"
VIAddVersionKey /LANG=1033 "FileVersion" "1.1.0"
VIAddVersionKey /LANG=1033 "ProductVersion" "1.1.0"
VIAddVersionKey /LANG=1033 "LegalCopyright" "Muhawwil"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\Muhawwil.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open Muhawwil"
!define MUI_FINISHPAGE_LINK "Optional: LibreOffice for additional document formats"
!define MUI_FINISHPAGE_LINK_LOCATION "https://www.libreoffice.org/download/download-libreoffice/"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  ${GetParameters} $0
  ${GetOptions} $0 "/FRONTEND" $1
  ${IfNot} ${Errors}
    StrCpy $Frontend 1
  ${EndIf}
  ${IfNot} ${RunningX64}
    SetErrorLevel 10
    MessageBox MB_OK|MB_ICONSTOP "Muhawwil requires 64-bit Windows." /SD IDOK
    Abort
  ${EndIf}
  ${IfNot} ${AtLeastWin10}
    SetErrorLevel 10
    MessageBox MB_OK|MB_ICONSTOP "Muhawwil requires Windows 10 or Windows 11." /SD IDOK
    Abort
  ${EndIf}
  SetShellVarContext current
FunctionEnd

Function WebViewVersion
  SetRegView 32
  ReadRegStr $0 HKLM "${WEBVIEW2}" "pv"
  ${If} $0 == ""
  ${OrIf} $0 == "0.0.0.0"
    ReadRegStr $0 HKCU "${WEBVIEW2}" "pv"
  ${EndIf}
  SetRegView 64
  ${If} $0 == ""
  ${OrIf} $0 == "0.0.0.0"
    ReadRegStr $0 HKCU "${WEBVIEW2}" "pv"
  ${EndIf}
FunctionEnd

Function EnsureWebView
  Call WebViewVersion
  ${If} $0 != ""
  ${AndIf} $0 != "0.0.0.0"
    Return
  ${EndIf}
  DetailPrint "Installing Microsoft Edge WebView2 Runtime. Internet access is required."
  InitPluginsDir
  SetOutPath "$PLUGINSDIR"
  File "MicrosoftEdgeWebview2Setup.exe"
  ExecWait '"$PLUGINSDIR\MicrosoftEdgeWebview2Setup.exe" /silent /install' $1
  Call WebViewVersion
  ${If} $0 == ""
  ${OrIf} $0 == "0.0.0.0"
    SetErrorLevel 12
    MessageBox MB_OK|MB_ICONSTOP "WebView2 could not be installed (code $1). Connect to the internet or install Microsoft Edge WebView2 Runtime, then run Setup again." /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

Section "Muhawwil" Install
  !insertmacro Report 8
  !ifdef EXTRACT_TEST
    ; Verification builds have no writes to the host registry or Start menu.
  !else
    IfFileExists "$INSTDIR\Muhawwil.exe" 0 no_previous_install
      ExecWait '"$INSTDIR\Muhawwil.exe" --setup-check' $0
      ${If} $0 == 2
        SetErrorLevel 11
        MessageBox MB_OK|MB_ICONSTOP "Close Muhawwil using its icon by the clock, then run Setup again." /SD IDOK
        Abort
      ${EndIf}
    no_previous_install:
    Call EnsureWebView
  !endif
  SetOutPath "$INSTDIR"
  SetOverwrite on
  ClearErrors
  !include "install-payload.nsh"
  IfErrors 0 +3
    SetErrorLevel 1
    Abort "Some files couldn't be installed. Close Muhawwil completely and try again."
  !ifndef EXTRACT_TEST
    WriteUninstaller "$INSTDIR\Uninstall.exe"
    CreateShortcut "$SMPROGRAMS\مُحوّل.lnk" "$INSTDIR\Muhawwil.exe" '' "$INSTDIR\Muhawwil.exe"
    WriteRegStr HKCU "${APPKEY}" "DisplayName" "مُحوّل"
    WriteRegStr HKCU "${APPKEY}" "DisplayVersion" "1.1.0"
    WriteRegStr HKCU "${APPKEY}" "Publisher" "مُحوّل"
    WriteRegStr HKCU "${APPKEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${APPKEY}" "DisplayIcon" "$INSTDIR\Muhawwil.exe"
    WriteRegStr HKCU "${APPKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegDWORD HKCU "${APPKEY}" "NoModify" 1
    WriteRegDWORD HKCU "${APPKEY}" "NoRepair" 1
  !endif
  ${If} ${Errors}
    SetErrorLevel 1
    Abort
  ${EndIf}
  !ifndef EXTRACT_TEST
    Delete "$SMPROGRAMS\Muhawwil\Muhawwil.lnk"
    RMDir "$SMPROGRAMS\Muhawwil"
    ClearErrors
  !endif
  !insertmacro Report 99
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  SetRegView 64
  ExecWait '"$INSTDIR\Muhawwil.exe" --setup-check' $0
  ${If} $0 == 2
    MessageBox MB_OK|MB_ICONSTOP "Close Muhawwil from its tray icon before uninstalling." /SD IDOK
    Abort
  ${EndIf}
  ; Delete only packaging-owned files. Preserve preferences, history and user files.
  !include "uninstall-files.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  Delete "$SMPROGRAMS\مُحوّل.lnk"
  Delete "$SMPROGRAMS\Muhawwil\Muhawwil.lnk"
  RMDir "$SMPROGRAMS\Muhawwil"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${APPKEY}"
SectionEnd
