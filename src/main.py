# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

import sys
from argparse import ArgumentParser, RawTextHelpFormatter
# from os.path import (exists as ospath_exists, dirname as ospath_dirname,
#                      abspath as ospath_abspath, join as ospath_join,)
from pathlib import Path
import logging

from PySide6.QtWidgets import QApplication, QMainWindow, QLabel
from PySide6.QtGui import QPixmap, QIcon, QPainter, QColor
from PySide6.QtCore import QLocale, Qt, QTimer, QStandardPaths

from utils import common
from settings import *
from utils.config import Config
from utils.download import Cache
from gui.mainwindow import MainWindow

def checkConfig(config):

  common.configDir.mkdir(parents=True, exist_ok=True)

  if common.config.getValue('cacheDir'):
    common.cacheDir = Path(common.config.getValue('cacheDir'))
  else:
    # first time
    common.cacheDir = Path(QStandardPaths.writableLocation(
      QStandardPaths.StandardLocation.CacheLocation)).expanduser() / APP_NAME_LOW
    common.cacheDir.mkdir(parents=True, exist_ok=True)
    common.config.setValue('cacheDir', common.cacheDir)

  l = list(MAP_SOURCES.keys())
  if not config.getValue('mapSource') in l:
    config.setValue('mapSource', l[0])

  l = list(DEM_SOURCES.keys())
  if not config.getValue('demSource') in l:
    config.setValue('demSource', l[0])

  try:
    lat, lon = config.getValue('center')
    valid = -90 <= lat <= 90 and -180 <= lon <= 180
  except (TypeError, ValueError): # not two numbers
    valid = False
  if not valid:
    config.setValue('center', DEFAULT_CONFIG['StartValues']['center'])

  zoom = config.getValue('zoom')
  mapSource = MAP_SOURCES[config.getValue('mapSource')]
  if ( type(zoom) is not int
       or not mapSource['minZoom'] <= zoom <= mapSource['maxZoom'] ):
    config.setValue('zoom', DEFAULT_CONFIG['StartValues']['zoom'])

def initialize():
  """
  Go back to the state of the first start:
  clear the cache, remove the configuration file and the previous logs
  """
  # the cache directory is read from the configuration: clear it first
  Cache().clear()
  for file in [common.configDir / CONFIG_FILE,
               *common.configDir.glob(f'{APP_NAME_LOW}_*.log')]:
    try:
      file.unlink(missing_ok=True)
    except OSError as e: # in use
      common.logger.error(f"unable to remove {file}: {e}")

  common.config = Config(common.configDir, CONFIG_FILE)
  checkConfig(common.config)

def generateAppIcon():
  label = QLabel()
  label.setAlignment(Qt.AlignmentFlag.AlignCenter)
  c = QColor('#147828')
  label.setStyleSheet("background-color: transparent; font-size:128px; color: #147828")
  label.setText("\u2618")
  label.resize(128,128)
  pixmap = QPixmap(label.size())
  pixmap.fill(QColor(0, 0, 0, 0))
  label.render(pixmap)
  return QIcon(pixmap)

def setLogger(logLevel):
  common.logger.setLevel(logLevel)

  consoleHandler = logging.StreamHandler()
  consoleHandler.setLevel(logLevel)
  formatter = logging.Formatter('%(name)s - %(levelname)s - %(filename)s - %(message)s')
  consoleHandler.setFormatter(formatter)
  common.logger.addHandler(consoleHandler)

  if logLevel == logging.DEBUG:
    logFile = common.configDir / f'{APP_NAME_LOW}_{APP_VER}.log'
    print("===========>",logFile)
    fileHandler = logging.FileHandler(logFile)
    fileHandler.setLevel(logging.DEBUG)
    formatter = logging.Formatter('%(levelname)s - %(filename)s - %(message)s')
    fileHandler.setFormatter(formatter)
    common.logger.addHandler(fileHandler)
    common.logger.debug("============================================")

def parseArguments():
  parser = ArgumentParser(description="Highking route planner",
                              formatter_class=RawTextHelpFormatter)
  parser.add_argument('-d','--debug',
                      action='store_true', dest='debug', default=False,
                      help = 'debug mode')
  parser.add_argument('-i','--initialize',
                      action='store_true', dest='initialize', default=False,
                      help = 'start as the first time: remove the settings,\n'
                             'the logs and the downloaded tiles')
  parser.add_argument('filePath', type=str, nargs='?', help='gpx file')

  return parser.parse_args()

class Application(QApplication):
  def __init__(self):
    super().__init__()

    self.setApplicationName(APP_NAME)

    # same style on all the systems, the colors still follow the system theme
    self.setStyle('Fusion')

    self.mainWindow: QMainWindow | None = None
    self.setWindowIcon(generateAppIcon())

    self.setStyleSheet("""
        QWidget:focus {
        border: 2px solid palette(light);
        /* background-color: palette(light); */}
        """)

    self.styleHints().colorSchemeChanged.connect(self.onColorSchemeChanged)

  def onColorSchemeChanged(self):
    # the widgets keep their old colors until the style sheet is applied again
    # (delayed, to be done once the new palette is set)
    QTimer.singleShot(0, self.reloadStyleSheet)

  def reloadStyleSheet(self):
    styleSheet = self.styleSheet()
    self.setStyleSheet('')
    self.setStyleSheet(styleSheet)

def main():

  args = parseArguments()

  if getattr(sys, "frozen", False):
    # pyinstaller exe file
    common.appDir = Path(sys.executable).resolve().parent
  else:
    # running from source
    common.appDir = Path(__file__).resolve().parent.parent

  common.configDir = Path(QStandardPaths.writableLocation(
    QStandardPaths.StandardLocation.ConfigLocation)).expanduser() / APP_NAME_LOW

  common.config = Config(common.configDir,CONFIG_FILE)

  checkConfig(common.config)

  if args.initialize:
    initialize()

  if args.debug:
    common.debug = True
    setLogger(logging.DEBUG)
  else:
    common.debug = False
    setLogger(logging.ERROR)

  # use '.' as decimal separator whatever the system language
  QLocale.setDefault(QLocale.c())

  app = Application()

  app.mainWindow = MainWindow(args.filePath)

  app.mainWindow.initialize()

  r = app.exec()

  sys.exit(r)

if __name__ == '__main__':
  main()
