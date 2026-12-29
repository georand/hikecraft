# -*- coding: utf-8 -*-
"""
 HikeCraft
 author: georand
 source: https://github.com/georand/hikecraft
 date: 2026
"""

import os, threading
import requests
from requests.exceptions import ChunkedEncodingError, ConnectionError
from base64 import b64encode, b64decode
from enum import Enum, auto

from PySide6.QtCore import QObject, QRunnable, QStandardPaths

from utils import common
from settings import *


class TileState(Enum):
    EMPTY = auto()
    QUEUED = auto()
    RUNNING = auto()
    LOADED = auto()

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
    with Cache.cleanLock: # only one thread cleans at a time
      self._clean()

  def _clean(self):
    dirSize = sum(f.stat().st_size for f in self.path.glob('**/*') if f.is_file())
    # only files, and not the ones being written
    files = sorted([p for p in self.path.iterdir()
                    if p.is_file() and p.suffix != '.part'], key=lambda p: p.stat().st_mtime, reverse = True)
    while len(files) > 2  and dirSize > self.maxSize:
      f = files.pop()
      if not str(f.name) in self.keepList:
        dirSize -= f.stat().st_size
        f.unlink()
