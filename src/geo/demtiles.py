# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from zipfile import BadZipFile
from zlib import error as ZlibError
from math import floor as math_floor
import threading

import numpy as np

from PySide6.QtCore import (QObject, Signal, Slot,
                            QRunnable, Slot, QThreadPool)

from utils import common
from settings import *
from geo.demsources import getDemSource, encodeAuth, NO_DATA
from utils.download import Download, Cache, TileState, Failures

class DemDownload(Download):
  def __init__(self, tile, callback, stopEvent, source):
    super().__init__(tile, self.onDownloaded, stopEvent,
                     encodeAuth(source.getAuth()))
    self.tileType = 'demSource'
    self.source = source
    self.sendResult = callback

  def onDownloaded(self, tile, errorStatus):
    # decode the file here, in the download thread, to keep the GUI responsive
    if not errorStatus:
      try:
        tile['decoded'] = self.source.decode(
          self.cache.path.joinpath(tile['fileName']))
      except (BadZipFile, ZlibError, EOFError, KeyError, ValueError, OSError):
        # corrupted file
        try:
          self.cache.removeData(tile['fileName'])
        except OSError: # in use
          pass
        errorStatus = 520
    elif errorStatus == 404 and self.source.isSea(tile['tileID']):
      tile['decoded'] = np.zeros((2, 2), np.int16) # flat tile at 0 m
      errorStatus = None
    self.sendResult(tile, errorStatus)

class DemTiles(QObject):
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
    self.authFailed = False # wrong credentials, wait for new ones

  def downloadTile(self, latLon):
    lat, lon = math_floor(latLon[0]), math_floor(latLon[1])
    tileID = (lat, lon)

    if not tileID in self.tiles.keys():
      # add tile
      self.tiles[tileID] = {'tileID':tileID, 'data':None,
                            'url':None, 'fileName':None,
                            'state': TileState.EMPTY}
      self.tileAccess.insert(0, tileID)
    elif self.tiles[tileID]['data'] is not None:
      # tile already loaded in memory
      self.tileReceived.emit(tileID, None)
      return
    elif  self.tiles[tileID]['state'] in (TileState.QUEUED, TileState.RUNNING):
      # tile already beeing downloaded
      return

    source = getDemSource()
    status = self.failures.getBlockingStatus(tileID)
    if ( not status and source.needsAuth
         and (self.authFailed or self.getAuth()[0] is None)
         and not self.cache.check(source.getFileName(tileID)) ):
      status = 401 # no request without valid credentials
    if status:
      # do not insist after a failure
      self.tileReceived.emit(tileID, status)
      return

    self.tiles[tileID]['url'] = source.getUrl(tileID)
    self.tiles[tileID]['fileName'] = source.getFileName(tileID)
    download = DemDownload(tile=self.tiles[tileID],
                           callback=self.downloadDone.emit,
                           stopEvent=self.stopEvent,
                           source=source)
    self.tiles[tileID]['state'] = TileState.QUEUED
    self.threadPool.start(download)

  def receiveTile(self, tile, errorStatus):
    # ignore late results for tiles that have been flushed
    if self.tiles.get(tile['tileID']) is not tile:
      return
    if not errorStatus:
      tile['data'] = tile.pop('decoded')

    tile['state'] = TileState.EMPTY if errorStatus else TileState.LOADED
    if not errorStatus:
      self.failures.remove(tile['tileID'])
    elif errorStatus == 401:
      # not related to the tile: stop all the downloads
      if not self.authFailed: # log only once
        self.logFailure(common.logger.error, tile, errorStatus)
        self.authFailed = True
        self.abortRunningDownloads()
    elif errorStatus != 499: # an abort is not a failure
      self.logFailure(common.logger.error if errorStatus in PERMANENT_ERRORS
                      else common.logger.warning, tile, errorStatus)
      self.failures.add(tile['tileID'], errorStatus)

    self.tileReceived.emit(tile['tileID'], errorStatus)
    if not errorStatus:
      # flush tiles if we have passed the memory limit
      self.flushTiles()

  def logFailure(self, log, tile, errorStatus):
    log("HTTP error {}, while downloading DEM tile {} ({})".format(
      errorStatus, tile['tileID'], tile['url']))

  def onAuthChanged(self):
    # the credentials have changed: forget the previous failures
    self.stopDownloads()
    self.authFailed = False
    self.failures.clear()
    # late results are ignored for the removed tiles
    self.tiles = {k:t for k, t in self.tiles.items() if t['data'] is not None}
    self.tileAccess = [k for k in self.tileAccess if k in self.tiles]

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
    self.abortRunningDownloads()
    if waitForFinish:
      self.waitforAllDownloadToFinish()

  def abortRunningDownloads(self):
    self.stopEvent.set()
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
      # keep the most recently accessed tiles
      # (the ones being downloaded are not loaded yet, so never removed)
      loaded = [k for k in self.tileAccess if self.tiles[k]['data'] is not None]
      for tileID in loaded[MAX_DEM_TILES:]:
        self.tileAccess.remove(tileID)
        del self.tiles[tileID]

  def getAuth(self):
    return getDemSource().getAuth()

  def checkAuth(self, auth, demSource):
    '''
    verify the credentials auth: tuple(username, password)
    demSource: key of the source to check
    return None if they are valid, or else an HTTP error code
    '''
    return getDemSource(demSource).checkAuth(auth)

  def getElevation(self, latLon):
    '''
    return MIN_ELEVATION and request the tile if it is not loaded yet
    '''
    tileID = (math_floor(latLon[0]), math_floor(latLon[1]))

    if tileID not in self.tiles or self.tiles[tileID]['data'] is None:
      self.downloadTile(latLon)
      # set a dummy elevation while waiting for the real data to be downloaded
      return MIN_ELEVATION

    if self.tileAccess[0] != tileID:
      self.tileAccess.remove(tileID)
      self.tileAccess.insert(0, tileID)

    return self.getLoadedElevation(latLon)

  def getLoadedElevation(self, latLon):
    '''
      elevation computed using bilinear interpolation
      return MIN_ELEVATION if the tile is not loaded, without requesting it
    '''
    tileID = (math_floor(latLon[0]), math_floor(latLon[1]))
    data = self.tiles[tileID]['data'] if tileID in self.tiles else None
    if data is None:
      return MIN_ELEVATION

    rows, cols = data.shape
    # get coordinate position in the tile
    # n samples per side -> n-1 intervals
    x = (latLon[1] % 1) * (cols - 1)
    y = (1 - latLon[0] % 1) * (rows - 1) # row 0 is north
    # retrieve neighbors values
    v = [[0,0],[0,0]]
    for i in range(0,2):
      for j in range(0,2):
        xx = min(int(x) + i, cols - 1)
        yy = min(int(y) + j, rows - 1) # next row is south
        v[i][j] = int(data[yy, xx])
    # replace the missing data by a valid neighbor
    valid = [h for row in v for h in row if h != NO_DATA]
    if not valid:
      return MIN_ELEVATION
    v = [[h if h != NO_DATA else valid[0] for h in row] for row in v]
    # bilinear interpolation between neighbors
    elevation =  (  v[0][0] * (1 - x % 1) * (1 - y % 1)
                  + v[1][0] * (x % 1)     * (1 - y % 1)
                  + v[0][1] * (1 - x % 1) * (y % 1)
                  + v[1][1] * (x % 1)     * (y % 1) )

    return(round(elevation))
