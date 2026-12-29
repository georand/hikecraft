# -*- coding: utf-8 -*-
"""
 HikeCraft
 author: georand
 source: https://github.com/georand/hikecraft
 date: 2026
"""

import threading

from PySide6.QtCore import (QObject, Signal, Slot,
                            QRunnable, Slot, QThreadPool)
from PySide6.QtGui import (QImage, QPixmap)

from utils import common
from settings import *
from utils.download import Download, Cache, TileState, Failures
from geo.geotools import getLatLonFromMapTileId

class MapDownload(Download):
  def __init__(self, tile, callback, stopEvent):
    super().__init__(tile, callback, stopEvent)

class MapTiles(QObject):
  tileReceived = Signal(object, object)
  downloadDone = Signal(object, object)
  def __init__(self, parent=None):
    QObject.__init__(self, parent=parent)

    self.cache = Cache(CACHE_MAX_SIZE)
    self.tiles = {}
    self.tileAccess = [] # list of stored tileID oredered by last access
    self.threadPool = QThreadPool()
    self.threadPool.setMaxThreadCount(MAX_DOWNLOAD_THREADS)
    self.stopEvent = threading.Event()
    self.downloadDone.connect(self.receiveTile)
    self.failures = Failures(self.downloadTile)

  def downloadTile(self, tileID):
    if len(self.tiles) > MAX_MAP_TILES:
      # flush tiles if we have passed the memory limit
      self.flushTiles()

    if not tileID in self.tiles.keys():
      # add tile
      self.tiles[tileID] = {'tileID':tileID, 'pixmap':None, 'latLonNO':None,
                            'url':None, 'fileName':None,
                            'state': TileState.EMPTY}

      self.tileAccess.insert(0, tileID)
    elif self.tiles[tileID]['pixmap'] is not None:
      # tile already loaded in memory
      self.tileReceived.emit(tileID, None)
      return
    elif  self.tiles[tileID]['state'] in (TileState.QUEUED, TileState.RUNNING):
      # tile already beeing downloaded
      return

    status = self.failures.getBlockingStatus(tileID)
    if status:
      # do not insist after a failure
      self.tileReceived.emit(tileID, status)
      return

    mapSource = MAP_SOURCES[common.config.getValue('mapSource')]
    url = mapSource['url'].format(tileID[2], tileID[0], tileID[1])
    fileName = mapSource['fileName'].format(
      mapSource['name'], tileID[2], tileID[0], tileID[1])
    self.tiles[tileID]['url']=url
    self.tiles[tileID]['fileName']=fileName
    download = MapDownload(tile=self.tiles[tileID],
                             callback=self.downloadDone.emit,
                             stopEvent=self.stopEvent)
    self.tiles[tileID]['state'] = TileState.QUEUED
    self.threadPool.start(download)


  def receiveTile(self, tile, errorStatus):
    # ignore late results for tiles that have been flushed
    if self.tiles.get(tile['tileID']) is not tile:
      return
    if not errorStatus:
      # read tile from cache
      filePath = self.cache.check(tile['fileName'])
      # handle a missing or corrupted file
      image = QImage()
      if filePath and image.load(str(filePath)):
        tile['pixmap'] = QPixmap(image)
        tile['latLonNO'] = getLatLonFromMapTileId(tile['tileID'])
      else:
        self.cache.removeData(tile['fileName'])
        errorStatus = 520

    if not errorStatus:
      self.failures.remove(tile['tileID'])
    elif errorStatus != 499: # an abort is not a failure
      log = ( common.logger.error if errorStatus in PERMANENT_ERRORS
              else common.logger.warning )
      log("HTTP error {}, while downloading map tile {} ({})".format(
        errorStatus, tile['tileID'], tile['url']))
      self.failures.add(tile['tileID'], errorStatus)

    tile['state'] = TileState.EMPTY if errorStatus else TileState.LOADED
    self.tileReceived.emit(tile['tileID'], errorStatus)

  def clearPendingDownloads(self):
    # remove all the waiting tasks
    self.threadPool.clear()
    # queued tasks never call back, so reset their state
    for tile in self.tiles.values():
      if tile['state'] == TileState.QUEUED:
        tile['state'] = TileState.EMPTY

  def stopDownloads(self, waitForFinish=False):
    self.clearPendingDownloads()
    self.failures.clear(onlyWaiting=True)
    # stop all the running tasks
    self.stopEvent.set()
    if waitForFinish:
      self.waitforAllDownloadToFinish()
    # new event for the next batch, old tasks keep the set one
    self.stopEvent = threading.Event()

  def waitforAllDownloadToFinish(self):
    self.threadPool.waitForDone(10000)

  def flushTiles(self, fullFlush=False):
    if fullFlush:
      # stop all downloads and remove all the tiles
      self.stopDownloads(waitForFinish=True)
      self.tileAccess=[]
      self.tiles = {}
      self.failures.clear()
    else:
      # keep only 20% of the most recently accessed tiles
      for _ in range(int(MAX_MAP_TILES * 0.8)):
        if self.tileAccess:
          tileID = self.tileAccess.pop()
          del self.tiles[tileID]

  def getTile(self, tileID):
    if tileID in self.tiles.keys():
      self.tileAccess.remove(tileID)
      self.tileAccess.insert(0, tileID)
      return self.tiles[tileID]
    else:
      return None

  def getPixmap(self, tileID):
    if tileID in self.tiles :
      return self.tiles[tileID]['pixmap']
    else:
      return None

  def getLatLon(self, tileID):
    if tileID in self.tiles :
      return self.tiles[tileID]['latLonNO'] or [0,0]
    else:
      return [0,0]

  def getTileResolution(self):
    return MAP_SOURCES[common.config.getValue('mapSource')]['resolution']

  def getAttribution(self):
    return MAP_SOURCES[common.config.getValue('mapSource')]['attribution']

  def getMinZoom(self):
    return MAP_SOURCES[common.config.getValue('mapSource')]['minZoom']

  def getMaxZoom(self):
    return MAP_SOURCES[common.config.getValue('mapSource')]['maxZoom']

  def checkTileInCache(self, tileID):
    mapSource = MAP_SOURCES[common.config.getValue('mapSource')]
    fileName = mapSource['fileName'].format(
      mapSource['name'], tileID[2], tileID[0], tileID[1])
    return self.cache.check(fileName)
