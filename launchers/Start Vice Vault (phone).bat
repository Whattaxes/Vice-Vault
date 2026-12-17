@echo off
rem Vice Vault - a modified version of Save Garage. Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
rem Phone mode: starts Vice Vault so your phone (on the same Wi-Fi as this PC) can use it. A QR code opens in your browser:
rem scan it with your phone. This PC does the work (the Xbox sign-in, pulling and pushing saves): keep this window open.
rem The first time, Windows may ask whether Python can use the network: allow it on Private networks only.
call "%~dp0Start Vice Vault.bat" --phone
