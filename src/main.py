# -*- coding: utf-8 -*-
"""
 HikeCraft
 author: georand
 source: https://github.com/georand/hikecraft
 date: 2026
"""

import sys
from argparse import ArgumentParser, RawTextHelpFormatter
# from os.path import (exists as ospath_exists, dirname as ospath_dirname,
#                      abspath as ospath_abspath, join as ospath_join,)
from pathlib import Path
from shutil import copy as sh_copy
import logging

from PySide6.QtWidgets import QApplication, QMainWindow, QLabel
from PySide6.QtGui import QPixmap, QIcon, QPainter, QColor
from PySide6.QtCore import Qt, QTimer, QStandardPaths

from utils import common
from settings import *
from utils.config import Config
from gui.mainwindow import MainWindow

def isPyinstaller() -> bool:
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")

def initialSettings():

  if isPyinstaller():
    common.appDir = Path(sys.argv[0]).resolve().parent.expanduser()     
  else:
    common.appDir = Path(sys.argv[0]).resolve().parent.parent.expanduser()

  common.dataDir = Path(QStandardPaths.writableLocation(
    QStandardPaths.StandardLocation.AppDataLocation)).expanduser() / APP_NAME_LOW
  firstTime = (not common.dataDir.exists())
  common.dataDir.mkdir(parents=True, exist_ok=True)
    
  common.configDir = Path(QStandardPaths.writableLocation(
    QStandardPaths.StandardLocation.ConfigLocation)).expanduser() / APP_NAME_LOW
  common.configDir.mkdir(parents=True, exist_ok=True)
    
  common.cacheDir = Path(QStandardPaths.writableLocation(
    QStandardPaths.StandardLocation.CacheLocation)).expanduser() / APP_NAME_LOW
  common.cacheDir.mkdir(parents=True, exist_ok=True)

  print(Path(sys.argv[0]).resolve())
  print(common.appDir) 
  print(common.dataDir)
  print(common.configDir)
  print(common.cacheDir)

  # copy example file to data dir
  if firstTime:
    src = common.appDir / EXAMPLE_DIR / EXAMPLE_FILE
    dest = common.dataDir / EXAMPLE_FILE
    sh_copy(src, dest)

  return firstTime

def checkConfig(config):
  if not config.getValue('dataDir'):
    config.setValue('dataDir', common.dataDir)
  else:
    common.dataDir = Path(config.getValue('dataDir'))

  l = list(MAP_SOURCES.keys())
  if not config.getValue('mapSource') in l:
    config.setValue('mapSource', l[0])

  l = list(DEM_SOURCES.keys())
  if not config.getValue('demSource') in l:
    config.setValue('demSource', l[0])

  center = config.getValue('center')
  if center[0] < -90 or center[0] > 90 or center[1] < -180 or center[1] > 180:
    config.setValue('center', DEFAULT_CONFIG['Startup']['center'])

  zoom = config.getValue('zoom')
  mapSource = MAP_SOURCES[config.getValue('mapSource')]
  if not zoom in range(mapSource['minZoom'], mapSource['maxZoom']):
    config.setValue('zoom', DEFAULT_CONFIG['StartValues']['zoom'])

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
    logFile = Path(common.dataDir) / f'{APP_NAME_LOW}_{APP_VER}.log'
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
  parser.add_argument('filePath', type=str, nargs='?', help='gpx file')

  return parser.parse_args()

class Application(QApplication):
  def __init__(self):
    super().__init__()

    self.setApplicationName(APP_NAME)

    self.mainWindow: QMainWindow | None = None
    self.setWindowIcon(generateAppIcon())

    self.setStyleSheet("""
        QWidget:focus {
        border: 2px solid palette(light);
        /* background-color: palette(light); */}
        """)

if __name__ == '__main__':

  args = parseArguments()

  firstTime = initialSettings()

  if firstTime:
    filePath = common.dataDir / EXAMPLE_FILE
  else:
    filePath = args.filePath

  print("**************",filePath)

  common.config = Config(common.configDir,CONFIG_FILE)

  checkConfig(common.config)

  if args.debug:
    common.debug = True
    setLogger(logging.DEBUG)
  else:
    common.debug = False
    setLogger(logging.ERROR)

  app = Application()

  app.mainWindow = MainWindow(filePath)

  app.mainWindow.initialize()

  r = app.exec()

  sys.exit(r)
