# -*- coding: utf-8 -*-
"""
 HikeCraft
 author: georand
 source: https://github.com/georand/hikecraft
 date: 2026
"""

'''
Documentation
https://lpdaac.usgs.gov/products/srtmgl1v003/
https://www.arcgis.com/home/item.html?id=cadb028a356046479fcda5207a235560
'''

from zipfile import ZipFile, BadZipFile
from struct import unpack as struct_unpack
from re import search as re_search
from math import floor as math_floor
import threading
from base64 import b64encode, b64decode
import requests

from PySide6.QtCore import (QObject, Signal, Slot,
                            QRunnable, Slot, QThreadPool)

from utils import common
from settings import *
from utils.download import Download, Cache, TileState, Failures

def encodeAuth(auth):
  # requests only accepts latin-1 strings, but any bytes
  return tuple(e.encode('utf-8') if e else None for e in auth)

class DemDownload(Download):
  def __init__(self, tile, callback, stopEvent, auth = (None, None)):
    super().__init__(tile, callback, stopEvent, auth)
    self.tileType = 'demSource'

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

    status = self.failures.getBlockingStatus(tileID)
    if ( not status and (self.authFailed or self.getAuth()[0] is None)
         and not self.checkTileInCache(latLon) ):
      status = 401 # no request without valid credentials
    if status:
      # do not insist after a failure
      self.tileReceived.emit(tileID, status)
      return

    tileName = '{}{:02d}{}{:03d}'.format(
      'S' if lat < 0 else 'N', -lat if lat<0 else lat,
      'W' if lon < 0 else 'E', -lon if lon<0 else lon)
    demSource = DEM_SOURCES[common.config.getValue('demSource')]
    url = demSource['url'].format(tileName, tileName)
    fileName = demSource['fileName'].format(demSource['name'], tileName)
    self.tiles[tileID]['url']=url
    self.tiles[tileID]['fileName']=fileName
    download = DemDownload(tile=self.tiles[tileID],
                           callback=self.downloadDone.emit,
                           stopEvent=self.stopEvent,
                           auth=encodeAuth(self.getAuth()))
    self.tiles[tileID]['state'] = TileState.QUEUED
    self.threadPool.start(download)

  def receiveTile(self, tile, errorStatus):
    # ignore late results for tiles that have been flushed
    if self.tiles.get(tile['tileID']) is not tile:
      return
    if not errorStatus:
      # read tile from cache
      filePath = self.cache.check(tile['fileName'])
      try:
        with ZipFile(filePath) as z:
          fileName = tile['fileName'][:tile['fileName'].rfind('.')] # remove .zip
          uncompressedFileName = fileName.split('_')[1].split('.')[0]+'.hgt'
          with z.open(uncompressedFileName,'r') as f:
            tile['data'] = f.read()
      except (BadZipFile, KeyError, OSError, TypeError):
        self.cache.removeData(tile['fileName'])
        errorStatus = 520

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
    data = common.config.getValue('demAuth')
    if data:
      auth = tuple(b64decode(data).decode('utf-8').split(':', 1))
      if all(auth): # else the fields have been left empty
        return auth
    return (None, None)

  def checkAuth(self, auth = None):
    '''
    verify credentials for DEM access
    use the auth tuple(username, password) or the config authentication data
    return None if they are valid, or else an HTTP error code
    '''
    if not auth:
      auth = self.getAuth()
    if not all(auth):
      return 401
    try:
      with requests.session() as s:
        s.headers={'User-Agent':f'{APP_NAME}/{APP_VER}'}
        demSource = DEM_SOURCES[common.config.getValue('demSource')]
        url = demSource['url'].format('N45E006', 'N45E006')
        redirect = s.get(url, timeout=DOWNLOAD_TIMEOUT)
        r = s.get(redirect.url, stream=True, auth=encodeAuth(auth),
                  timeout=DOWNLOAD_TIMEOUT)
        r.raise_for_status()
    except requests.exceptions.HTTPError as e:
      return e.response.status_code
    # no network
    except (requests.exceptions.Timeout,
            requests.exceptions.ConnectionError):
      return 408
    except requests.exceptions.RequestException:
      return 520
    return None

  def checkTileInCache(self, latLon):
    lat, lon = math_floor(latLon[0]), math_floor(latLon[1])
    tileID = (lat, lon)
    tileName = '{}{:02d}{}{:03d}'.format(
      'S' if lat < 0 else 'N', -lat if lat<0 else lat,
      'W' if lon < 0 else 'E', -lon if lon<0 else lon)
    demSource = DEM_SOURCES[common.config.getValue('demSource')]
    fileName = demSource['fileName'].format(demSource['name'], tileName)
    return self.cache.check(fileName)

  def getElevation(self, latLon):
    '''
      DEM data are DEM_RESOLUTION x DEM_RESOLUTION big endian int16
      elevation computed using bilinear interpolation
    '''
    tileID = (math_floor(latLon[0]), math_floor(latLon[1]))

    if tileID not in self.tiles or self.tiles[tileID]['data'] is None:
      self.downloadTile(latLon)
      # set a dummy elevation while waiting for the real data to be downloaded
      return MIN_ELEVATION

    if self.tileAccess[0] != tileID:
      self.tileAccess.remove(tileID)
      self.tileAccess.insert(0, tileID)

    data= self.tiles[tileID]['data']
    res= DEM_SOURCES[common.config.getValue('demSource')]['resolution']
    # get coordinate position in the tile
    # res samples per side -> res-1 intervals
    x = (latLon[1] % 1) * (res - 1)
    y = (1 - latLon[0] % 1) * (res - 1) # row 0 is north
    # retrieve neighbors values
    v = [[0,0],[0,0]]
    for i in range(0,2):
      for j in range(0,2):
        xx = min(int(x) + i, res - 1)
        yy = min(int(y) + j, res - 1) # next row is south
        pos = (xx + yy * res) * 2
        v[i][j] = struct_unpack('>h',data[pos:pos+2])[0] # int16 big endian
    # MOD: -32768 marks missing data, replace it by a valid neighbor
    valid = [h for row in v for h in row if h != -32768]
    if not valid:
      return MIN_ELEVATION
    v = [[h if h != -32768 else valid[0] for h in row] for row in v]
    # bilinear interpolation between neighbors
    elevation =  (  v[0][0] * (1 - x % 1) * (1 - y % 1)
                  + v[1][0] * (x % 1)     * (1 - y % 1)
                  + v[0][1] * (1 - x % 1) * (y % 1)
                  + v[1][1] * (x % 1)     * (y % 1) )

    return(round(elevation))
