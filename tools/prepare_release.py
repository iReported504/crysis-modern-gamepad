# -*- coding: utf-8 -*-
"""
Gets everything that goes up to GitHub ready, in the release/ folder:
  release/MandoModerno_v<version>_<Controller>_ES.zip     Spanish downloads (for Releases)
  release/ModernGamepad_v<version>_<Controller>_EN.zip    English downloads
  release/repository/                                    the project files (code, README...)

Usage:  python -I tools/prepare_release.py
Build the variants with tools/build.py first (into the Mod/ folder).
"""
import os
import shutil
import sys
import zipfile

VERSION = '1.5'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(ROOT, 'Mod')
RELEASE = os.path.join(ROOT, 'release')
VARIANTS = ('Xbox_ES', 'Xbox_EN', 'PlayStation_ES', 'PlayStation_EN')
# Name of the mod in each language (for the zip names)
MOD_NAME = {'ES': 'MandoModerno', 'EN': 'ModernGamepad'}

# What goes into the repository (paths relative to the project root)
REPOSITORY = ['README.md', 'LICENSE', '.gitignore', 'docs', 'filter', 'package', 'tools']
# What stays out (build output and a throwaway preview image)
EXCLUDE_DIRS = {'build', '__pycache__'}
EXCLUDE_FILES = {'texture_preview.png'}


def make_zip(variant):
    src = os.path.join(MOD, variant)
    if not os.path.isdir(src):
        raise SystemExit('%s is missing: run tools/build.py first' % src)
    dst = os.path.join(RELEASE, '%s_v%s_%s.zip' % (MOD_NAME[variant[-2:]], VERSION, variant))
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
        for folder, subfolders, files in os.walk(src):
            subfolders.sort()
            for name in sorted(files):
                path = os.path.join(folder, name)
                z.write(path, os.path.relpath(path, src).replace(os.sep, '/'))
    print('  %s (%d bytes)' % (dst, os.path.getsize(dst)))
    return dst


def copy_repository():
    dst = os.path.join(RELEASE, 'repository')
    n = 0
    for item in REPOSITORY:
        src = os.path.join(ROOT, item)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(dst, item))
            n += 1
            continue
        for folder, subfolders, files in os.walk(src):
            subfolders[:] = sorted(s for s in subfolders if s not in EXCLUDE_DIRS)
            for name in sorted(files):
                if name in EXCLUDE_FILES or name.endswith('.pyc'):
                    continue
                path = os.path.join(folder, name)
                rel = os.path.relpath(path, ROOT)
                os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
                shutil.copy2(path, os.path.join(dst, rel))
                n += 1
    print('  %s (%d files)' % (dst, n))


def main():
    if os.path.isdir(RELEASE):
        shutil.rmtree(RELEASE)
    os.makedirs(os.path.join(RELEASE, 'repository'))
    print('== Downloads')
    for v in VARIANTS:
        make_zip(v)
    print('== Repository')
    copy_repository()


if __name__ == '__main__':
    sys.exit(main())
