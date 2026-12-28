# -*- coding: utf-8 -*-
"""
 HikeCraft
 author: georand
 source: https://github.com/georand/hikecraft
 date: 2026
"""

from logging import getLogger

from pathlib import Path

from PySide6.QtCore import QStandardPaths

from settings import *

debug = False

logger = getLogger(APP_NAME+'_'+APP_VER)
appDir = Path('.')
dataDir = Path('.')
configDir = Path('.')
cacheDir = Path('.')

config = None
