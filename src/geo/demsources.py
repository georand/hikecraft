# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

'''
Documentation
https://lpdaac.usgs.gov/products/srtmgl1v003/
https://www.arcgis.com/home/item.html?id=cadb028a356046479fcda5207a235560
https://copernicus-dem-30m.s3.amazonaws.com/readme.html
'''

from zipfile import ZipFile
from base64 import b64decode

import numpy as np
import requests

from utils import common
from settings import *
from geo.geotiff import readGeoTiff

NO_DATA = -32768 # marks the missing elevations

def encodeAuth(auth):
  # requests only accepts latin-1 strings, but any bytes
  return tuple(e.encode('utf-8') if e else None for e in auth)

class DemSource():
  needsAuth = False

  def __init__(self, key):
    self.settings = DEM_SOURCES[key]

  def getTileName(self, tileID):
    raise NotImplementedError

  def getUrl(self, tileID):
    tileName = self.getTileName(tileID)
    return self.settings['url'].format(tileName, tileName)

  def getFileName(self, tileID):
    # name in the cache
    return self.settings['fileName'].format(self.settings['name'],
                                            self.getTileName(tileID))

  def decode(self, filePath):
    '''
    read a tile file
    return a 2D int16 array: row 0 is north, column 0 is west,
    the borders are shared with the neighboring tiles
    '''
    raise NotImplementedError

  def isSea(self, tileID):
    # is it open sea if the server does not have this tile?
    return False

  def getAuth(self):
    # return (username, password)
    return (None, None)

  def checkAuth(self, auth):
    # return None if the credentials are valid, or else an HTTP error code
    return None

class EarthdataSource(DemSource):
  needsAuth = True

  def getTileName(self, tileID):
    lat, lon = tileID
    return '{}{:02d}{}{:03d}'.format('S' if lat < 0 else 'N', abs(lat),
                                     'W' if lon < 0 else 'E', abs(lon))

  def decode(self, filePath):
    # zip file with resolution x resolution big endian int16
    res = self.settings['resolution']
    # EarthData_N45E006.SRTMGL1.hgt.zip -> N45E006.hgt
    hgtFileName = filePath.name.split('_')[1].split('.')[0] + '.hgt'
    with ZipFile(filePath) as z:
      data = z.read(hgtFileName)
    return np.frombuffer(data, '>i2').reshape(res, res).astype(np.int16)

  def getAuth(self):
    data = common.config.getValue('earthdataAuth')
    if data:
      auth = tuple(b64decode(data).decode('utf-8').split(':', 1))
      if all(auth): # else the fields have been left empty
        return auth
    return (None, None)

  def checkAuth(self, auth):
    if not all(auth):
      return 401
    try:
      with requests.session() as s:
        s.headers={'User-Agent':f'{APP_NAME}/{APP_VER}'}
        redirect = s.get(self.getUrl((45, 6)), timeout=DOWNLOAD_TIMEOUT)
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

class CopernicusSource(DemSource):
  # land tiles that are not public, around Armenia and Azerbaijan: the ones
  # in the tileList.txt of copernicus-dem-90m but not of copernicus-dem-30m
  # {latitude: longitudes}
  NOT_PUBLIC = {38: (45, 46, 48, 49), 39: range(44, 50),
                40: range(43, 51), 41: range(43, 50)}

  def getTileName(self, tileID):
    lat, lon = tileID
    return '{}{:02d}_00_{}{:03d}_00'.format('S' if lat < 0 else 'N', abs(lat),
                                            'W' if lon < 0 else 'E', abs(lon))

  def decode(self, filePath):
    data = readGeoTiff(filePath)
    if data.shape[0] != self.settings['resolution']:
      raise ValueError(f"unexpected tile size: {data.shape}")
    # the south and east borders shared with the neighboring tiles are not
    # in the file: repeat the last row and column
    return np.pad(data, ((0, 1), (0, 1)), mode='edge')

  def isSea(self, tileID):
    lat, lon = tileID
    return lon not in self.NOT_PUBLIC.get(lat, ())

# same keys as DEM_SOURCES
demSources = {
  'cop': CopernicusSource('cop'),
  'ed': EarthdataSource('ed'),
}

def getDemSource(key=None):
  # return the source of the config by default
  return demSources[key or common.config.getValue('demSource')]
