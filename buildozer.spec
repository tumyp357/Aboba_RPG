[app]
title = Aboba RPG
package.name = abobarpg
package.domain = org.aboba

source.dir = .
source.include_exts = py,png,jpg,jpeg,webp,json
source.exclude_dirs = .github,bin,.buildozer,__pycache__
source.exclude_patterns = fix_images.py

version = 1.0
requirements = python3,kivy

orientation = portrait
fullscreen = 0

android.archs = arm64-v8a
android.accept_sdk_license = True
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1
