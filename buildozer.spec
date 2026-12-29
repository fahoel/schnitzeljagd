[app]
title = Schnitzeljagd
package.name = schnitzeljagd
package.domain = io.github.fahoel
version = 0.1.0

source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf
source.exclude_dirs = tests,venv,.venv,bin,build,photos,cache,.github

# Pinned versions of python3, Pillow and kivy override the python-for-android recipes.
# Keep them in line with requirements.txt.
requirements = python3==3.13.7,hostpython3==3.13.7,kivy==2.3.1,kivymd==1.2.0,Pillow==12.1.1,plyer==2.1.0,pyjnius,android,kivy_garden.mapview==1.0.6,geopy==2.4.1,geographiclib,requests==2.31.0,urllib3,certifi,idna,charset-normalizer,python-dotenv==1.0.1,openssl,sqlite3

orientation = portrait
fullscreen = 0

android.permissions = INTERNET,ACCESS_FINE_LOCATION,ACCESS_COARSE_LOCATION
android.api = 34
# the camera adapter relies on MediaStore inserts without storage permission (Android 10+)
android.minapi = 29
android.archs = arm64-v8a
android.accept_sdk_license = True

p4a.branch = v2026.05.09

[buildozer]
log_level = 2
warn_on_root = 0
