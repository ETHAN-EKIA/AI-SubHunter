"""
py2app setup script for macOS .app bundle
Usage:
    python setup.py py2app      # Build .app bundle
"""
from setuptools import setup

APP = ['main.py']
DATA_FILES = [('assets', ['assets/fonts'])]
OPTIONS = {
    'argv_emulation': False,
    'packages': ['PyQt6', 'whisper', 'torch'],
    'excludes': ['matplotlib', 'scipy', 'PIL', 'pandas', 'tensorflow'],
    'iconfile': 'assets/icon.icns',
    'plist': {
        'CFBundleName': 'AI SubHunter',
        'CFBundleDisplayName': 'AI SubHunter',
        'CFBundleIdentifier': 'com.aisubhunter.app',
        'CFBundleVersion': '1.0.0',
        'CFBundleShortVersionString': '1.0.0',
        'NSHighResolutionCapable': True,
        'LSMinimumSystemVersion': '11.0',
    },
    'arch': 'universal2',
}

setup(
    app=APP,
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
)
