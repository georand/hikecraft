# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

import os, threading
import requests
from requests.exceptions import ChunkedEncodingError, ConnectionError
from base64 import b64encode, b64decode
from enum import Enum, auto
from time import monotonic

from PySide6.QtCore import QObject, QRunnable, QStandardPaths, QTimer

from utils import common
from settings import *


class TileState(Enum):
    EMPTY = auto()
    QUEUED = auto()
    RUNNING = auto()
    LOADED = auto()

def getNbDownloads(tiles):
  # number of tiles waiting or being downloaded (or read from the cache)
  return sum(tile['state'] in (TileState.QUEUED, TileState.RUNNING)
             for tile in tiles.values())

class Failures():
  '''
  Remember the failed downloads, to limit the requests sent to the servers:
  - permanent errors: no more request
  - other errors: some delayed retries, then no request during a cooldown
  '''
  def __init__(self, retry):
    self.retry = retry # function called with the tileID to download it again
    self.tiles = {}

  def add(self, tileID, status):
    failure = {'status':status, 'count':0, 'waiting':False, 'until':None}
    if status not in PERMANENT_ERRORS:
      previous = self.tiles.get(tileID)
      # start again from the first retry once the cooldown is over
      if previous and previous['waiting']:
        failure['count'] = previous['count']
      if failure['count'] < len(RETRY_DELAYS):
        delay = RETRY_DELAYS[failure['count']]
        failure['count'] += 1
        failure['waiting'] = True
        QTimer.singleShot(delay*1000, lambda: self._onRetry(tileID, failure))
      else:
        failure['until'] = monotonic() + RETRY_COOLDOWN
    failure['blocked'] = True
    self.tiles[tileID] = failure

  def _onRetry(self, tileID, failure):
    # ignore the retries canceled or replaced in the meantime
    if self.tiles.get(tileID) is failure:
      failure['blocked'] = False
      self.retry(tileID)

  def remove(self, tileID):
    self.tiles.pop(tileID, None)

  def clear(self, onlyWaiting=False, onlyTemporary=False):
    self.tiles = {k:f for k, f in self.tiles.items()
                  if (onlyWaiting and not f['waiting'])
                  or (onlyTemporary and f['status'] in PERMANENT_ERRORS)}

  def getBlockingStatus(self, tileID):
    # return the error if the tile must not be requested now, or else None
    failure = self.tiles.get(tileID)
    if not failure or not failure['blocked']:
      return None
    if failure['until'] is not None and monotonic() >= failure['until']:
      return None
    return failure['status']

  def getErrors(self, tileIDs):
    # errors of the tiles that are in tileIDs
    return {f['status'] for k, f in self.tiles.items() if k in tileIDs}

  def willRetry(self, tileID):
    failure = self.tiles.get(tileID)
    return failure is not None and failure['waiting']

class Download(QRunnable):
  def __init__(self, tile, callback, stopEvent, auth = (None, None)):
    QRunnable.__init__(self)
    self.cache = Cache(CACHE_MAX_SIZE)
    self.tile = tile
    self.callback = callback
    self.stopEvent = stopEvent # shared by all the tasks of a batch
    self.auth = auth
    self.tileType = 'tile'

  def abort(self):
    # report a stopped download
    common.logger.info("download aborted for {}{}".format(
      self.tileType, self.tile['tileID']))
    self.callback(self.tile, 499)

  def run(self):
    self.tile['state'] = TileState.RUNNING

    if self.cache.check(self.tile['fileName']):
      # use cache for this tile
      self.callback(self.tile, None)
      common.logger.info("read {}{} from cache".format(
        self.tileType, self.tile['tileID']))
    else:
      # download since the tile is not in the cache
      if self.stopEvent.is_set():
        self.abort()
        return
      try:
        with requests.session() as s:
          s.headers={'User-Agent':f'{APP_NAME}/{APP_VER}'}
          if self.auth[0] is None:
            # map tiles
            r = s.get(self.tile['url'], stream=True,
                      timeout=DOWNLOAD_TIMEOUT)
          else:
            #dem tiles
            redirect = s.get(self.tile['url'], timeout=DOWNLOAD_TIMEOUT)
            r = s.get(redirect.url, stream=True, auth=self.auth,
                      timeout=DOWNLOAD_TIMEOUT)
          r.raise_for_status()
          data = bytearray()
          for chunk in r.iter_content(chunk_size=DOWNLOAD_CHUNK_SIZE):
            if self.stopEvent.is_set(): # stop without saving partial data
              self.abort()
              return
            if chunk: # filter out keep-alive chunks
              data.extend(chunk)
          # download success
          filePath = self.cache.saveData(self.tile['fileName'], data)
          self.callback(self.tile, None)
      except requests.exceptions.HTTPError as e:
        self.callback(self.tile, e.response.status_code)
      except requests.exceptions.Timeout as e:
        self.callback(self.tile, 408)
      except (ChunkedEncodingError, ConnectionError) as e:
        self.callback(self.tile, 408)
      except (requests.exceptions.RequestException, OSError) as e:
        common.logger.warning("download failed for {}{}: {}".format(
          self.tileType, self.tile['tileID'], e))
        self.callback(self.tile, 520)

class Cache():
  cleanLock = threading.Lock() # shared by all the threads

  def __init__(self, maxSize = CACHE_MAX_SIZE
               , keepList = None):
    '''
    a basic disk cache directory management

    path: cache path
    maxSize: cache max size in MB
    keep: list of filenames to be kept permanently
    '''
    self.maxSize = maxSize*1024*1024
    self.path = common.cacheDir
    self.keepList = keepList or []
    self.path.mkdir(parents=True, exist_ok=True)

  def check(self, filename):
    p = self.path.joinpath(filename)
    try:
      os.utime(p)
      return p
    except FileNotFoundError:
      return None

  def loadData(self, filename, crypt = False):
    path = self.path.joinpath(filename)
    data = None
    if path.exists():
      path.touch()
      with open(path,'rb') as f:
        data = f.read()
        if crypt:
          data = b64decode(data)
    return data

  def saveData(self, filename, data, crypt = False):
    if crypt:
      data = b64encode(data)
    path = self.path.joinpath(filename)
    # atomic write, a partial file is never seen in the cache
    tmp = path.with_name('{}.{}.part'.format(path.name, threading.get_ident()))
    with open(tmp,'wb') as f:
      f.write(data)
    tmp.replace(path)
    self.clean()
    return path

  def removeData(self, filename):
    filePath = self.path.joinpath(filename)
    if filePath.is_file():
      filePath.unlink()

  def clean(self):
    # remove the least recently used tiles if the cache exceeds its max size
    with Cache.cleanLock: # only one thread cleans at a time
      self._clean()

  def clear(self):
    # remove all the tiles
    with Cache.cleanLock:
      for _, _, p in self._getFiles():
        try:
          p.unlink()
        except OSError: # in use or already removed
          pass

  def getSize(self):
    # size of the tiles in bytes
    return sum(size for _, size, _ in self._getFiles())

  def _getFiles(self):
    # return a list of (last access, size, path)
    # only the tiles: the directory can contain other files
    prefixes = tuple(source['name'] + '_' for source in
                     (*MAP_SOURCES.values(), *DEM_SOURCES.values()))
    files = []
    if not self.path.is_dir(): # removed by the user
      return files
    for p in self.path.iterdir():
      # ignore the files being written
      if not p.name.startswith(prefixes) or p.suffix == '.part':
        continue
      try:
        stat = p.stat()
      except OSError: # removed by another thread in the meantime
        continue
      files.append((stat.st_mtime, stat.st_size, p))
    return files

  def _clean(self):
    files = self._getFiles()
    dirSize = sum(size for _, size, _ in files)

    # remove the least recently used files, but keep at least two of them
    files.sort(key=lambda f: f[0], reverse=True)
    while len(files) > 2 and dirSize > self.maxSize:
      _, size, p = files.pop()
      if p.name in self.keepList:
        continue
      try:
        p.unlink()
        dirSize -= size
      except OSError: # in use, try again next time
        pass
