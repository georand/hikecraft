# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from logging import getLogger

from pathlib import Path

from PySide6.QtCore import QStandardPaths

from settings import *

debug = False

logger = getLogger(APP_NAME+'_'+APP_VER)
appDir = Path('.')
configDir = Path('.')
cacheDir = Path('.')

config = None
