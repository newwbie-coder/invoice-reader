@echo off
cd /d "%~dp0"

set "TARGET=%~dp0START_INVOICE_REVIEW.bat"
set "DESKTOP=%USERPROFILE%\Desktop"
set "SHORTCUT=%DESKTOP%\Invoice Review.lnk"

powershell -NoProfile -Command ^
  "$s = (New-Object -ComObject WScript.Shell).CreateShortcut('%SHORTCUT%');" ^
  "$s.TargetPath = '%TARGET%';" ^
  "$s.WorkingDirectory = '%~dp0';" ^
  "$s.WindowStyle = 1;" ^
  "$s.Description = 'Bunty Toys Invoice Review';" ^
  "$s.Save()"

echo Desktop shortcut created: Invoice Review
pause
