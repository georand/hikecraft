# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from PySide6.QtWidgets import (QGraphicsScene, QLabel, )
from PySide6.QtGui import QPixmap
from PySide6.QtCore import (Qt, QTimer, QRectF, QPointF, QSizeF, )
from PySide6.QtGui import (QPixmap, QPainter, QFont, QPen, )

import math

from utils import common
from settings import *
from geo.geotools import (getMapTileIdFromlatLon, getLatLonFromMapTileId, )
from gui.mapitems import *
from geo.maptiles import *
from geo.demtiles import *

class MapScene(QGraphicsScene):
  def __init__(self, mapTiles, zoom, lat, lon, parent = None):
    super(MapScene, self).__init__(parent=parent)

    self.zoom = 0
    self.idTile00 = (0,0,0) # lat axis, lon axi, zoom
    self.visibleTileRect = []

    self.mapTiles = mapTiles
    self.mapTiles.tileReceived.connect(self.onNewMapTile)

    self.setSceneRect(QRectF(0, 0, 10, 10))

    self.initialize(zoom, [lat,lon])

    self.sceneRectChanged.connect(self.onSceneRectChanged)

  def initialize(self, zoom, latLon , makeCenter=True):
    '''
    initialize the background map and the visible rectangle
    latlon is displayed at the gven zoom level
    if makeCenter is True, latLon is positioned at the center
    else latLon keep its position in the window
    '''

    if makeCenter:
      # latLon will be positionned at the center
      shift = QPointF(0,0)
    else:
      # latLon will keep is current position
      shift = self.sceneRect().center() - self.getXYFromLatLon(latLon)

    # initialize the map tiles
    self.mapTiles.stopDownloads()# abort download related to previous zoom
    self.visibleTileRect = {}

    self.zoom = zoom
    # tile00 topleft is the origin of the scene
    self.idTile00 = getMapTileIdFromlatLon(latLon, self.zoom)

    # set the visible rectangle
    offsetLatLon = self.getXYFromLatLon(latLon)
    newTopLeft = ( QPointF(-self.sceneRect().width()/2,
                           -self.sceneRect().height()/2)
                   + offsetLatLon + shift )
    rect = QRectF(newTopLeft, self.sceneRect().size())
    if rect == self.sceneRect():
      # sceneRectChanged will not be emitted: request the tiles explicitly
      self.getSceneTiles()
      self.update()
    else:
      self.setSceneRect(rect)

    # reposition the markers (the lines will move accordingly)
    for item in self.items():
      if isinstance(item, MarkerBase):
        pos = self.getXYFromLatLon(item.latLon)
        item.moveTo(pos.x(), pos.y())

  def getSceneTiles(self, rect=None):
    '''
    create a dict of visisble tile (tileID: sceneRect)
    and download the tiles
    '''
    if not rect:
      rect = self.sceneRect()

    self.mapTiles.clearPendingDownloads()
    self.visibleTileRect = {}
    topLeftTile = self.getTileFromXY(rect.topLeft())
    bottomRightTile = self.getTileFromXY(rect.bottomRight())
    stepX = 1 if topLeftTile[0] < bottomRightTile[0] else -1
    stepY = 1 if topLeftTile[1] < bottomRightTile[1] else -1
    for x in range(topLeftTile[0], bottomRightTile[0]+stepX, stepX):
      for y in range (topLeftTile[1], bottomRightTile[1]+stepY, stepY):
        tileID = (x, y, self.zoom)
        rect = self.getTileSceneRect(tileID)
        self.visibleTileRect[tileID] = rect

    for tileID in self.visibleTileRect.keys():
      common.logger.info(f"request downloading map tile {tileID}")
      self.mapTiles.downloadTile(tileID)

  @Slot()
  def drawBackground(self, painter, drawRect):
    for tileID, rect in self.visibleTileRect.items():
      tile = self.mapTiles.getTile(tileID)
      if tile and tile['pixmap'] and rect.intersects(drawRect):
        painter.drawPixmap( rect.x(), rect.y(), tile['pixmap'])

    if common.debug: # display tileIDs and limits
      painter.save()
      penG = QPen(Qt.GlobalColor.green)
      penG.setWidth(0)
      penR = QPen(Qt.GlobalColor.red)
      penR.setWidth(0)
      for tileID, rect in self.visibleTileRect.items():
        tile = self.mapTiles.getTile(tileID)
        if tile and tile['pixmap'] and rect.intersects(drawRect):
          painter.setPen(penR)
        else:
          painter.setPen(penG)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        r = QRectF(rect.x(), rect.y(), 256, 256)
        painter.drawRect(r.adjusted(0, 0, -1, -1))   # keeps the border inside
        painter.drawText(r, Qt.AlignmentFlag.AlignCenter, str(tileID))
      painter.restore()

  @Slot()
  def onSceneRectChanged(self, rect):
    self.getSceneTiles(rect)

  @Slot()
  def onNewMapTile(self, tileID, errorStatus):
    if not tileID in self.visibleTileRect.keys():
      return
    elif errorStatus is None:
#      self.update(self.visibleTileRect[tileID])
      self.update(self.sceneRect())
    elif errorStatus == 499:
      # download aborted by a previous initialization
      # while the tile is visible again
      common.logger.info(f"retry downloading map tile {tileID}")
      self.mapTiles.downloadTile(tileID)
    # the other errors are handled by mapTiles

  def translateRect(self, delta):
    rect = QRectF(self.sceneRect().x() + delta.x(),
                  self.sceneRect().y() + delta.y(),
                  self.sceneRect().width(), self.sceneRect().height())
    self.setSceneRect(rect)

  def resizeRect(self, size):
    delta = (QSizeF(size) - self.sceneRect().size())/2
    rect = QRectF(self.sceneRect().x() - delta.width(),
                  self.sceneRect().y() - delta.height(),
                  size.width(), size.height())
    self.setSceneRect(rect)

  def changeZoom(self, deltaZoom, posXY = None):
    zoom = 0
    if deltaZoom > 0:
      zoom = self.zoom + 1
    if deltaZoom < 0:
      zoom = self.zoom - 1
    zoom = min( max(zoom, self.mapTiles.getMinZoom()),
                self.mapTiles.getMaxZoom())
    if zoom == self.zoom:
      return

    if posXY:
      self.initialize(zoom, self.getLatLonFromXY(posXY), False)
    else:
      self.initialize(zoom, self.getLatLonFromXY(self.sceneRect().center()))

  def getTileSceneRect(self, tileID):
    tileDim = self.mapTiles.getTileResolution()
    x = (tileID[0] - self.idTile00[0]) * tileDim
    y = (tileID[1] - self.idTile00[1]) * tileDim
    return QRectF(QPointF(x, y), QSizeF(tileDim, tileDim))

  def getTileFromXY(self, pos):
    '''
    get the tile ID containing the scene coordinate pos(QpointF)
    for the current zoom (self.zoom)
    '''
    tileDim = self.mapTiles.getTileResolution()

    xTile = math.floor(pos.x() / tileDim) + self.idTile00[0]
    yTile = math.floor(pos.y() / tileDim) + self.idTile00[1]

    maxTileIndex = (1 << self.zoom) -1

    return ( min(max(xTile, 0), maxTileIndex),
             min(max(yTile, 0), maxTileIndex),
             self.zoom)

  def getLatLonFromXY(self, pos):
    '''
    get the [latitude,longitude] at pos(QPointF) in the scene coordinates
    '''
    # tile containing (x,y)
    tileNO = self.getTileFromXY(pos)

    # tile SE
    tileSE = (tileNO[0]+1, tileNO[1]+1, self.zoom)

    # lat,lon of the NO, SE corner of the tile
    latLonNO = getLatLonFromMapTileId(tileNO)
    latLonSE = getLatLonFromMapTileId(tileSE)

    # interpolate
    tileDim = self.mapTiles.getTileResolution()
    delta = [(pos.x() % tileDim) / tileDim,
             (tileDim - (pos.y() % tileDim)) / tileDim]
    latLon = [ latLonSE[0] + delta[1] * (latLonNO[0] - latLonSE[0]),
               latLonNO[1] + delta[0] * (latLonSE[1] - latLonNO[1]) ]

    return latLon

  def getXYFromLatLon(self, latLon):
    '''
    get the position QPointF in the scene coordinates for [latitude,longitude]
    '''
    tileDim = self.mapTiles.getTileResolution()

    # tile containing latLon
    # (tile latLon coordinates correspond to the top left point of the tile)
    idTileNO = getMapTileIdFromlatLon(latLon, self.zoom)

    # tile (to get the (lat,lon) of the SE point of tileNO
    idTileSE = (idTileNO[0]+1, idTileNO[1]+1, self.zoom)

    # lat,lon of the NO, SE corner of the tile
    latLonNO = getLatLonFromMapTileId(idTileNO)
    latLonSE = getLatLonFromMapTileId(idTileSE)

    # XY position within the tileNO (the one containing latLon)
    pos = [ (latLon[1] - latLonNO[1]) / (latLonSE[1] - latLonNO[1]) * tileDim,
            (latLon[0] - latLonNO[0]) / (latLonSE[0] - latLonNO[0]) * tileDim]

    # XY position in the scene
    pos = QPointF(pos[0] + (idTileNO[0] - self.idTile00[0]) * tileDim,
                  pos[1] + (idTileNO[1] - self.idTile00[1]) * tileDim)

    return pos

  def goto(self, latLon):
    self.initialize(self.zoom, latLon)

  def latLonVisible(self, latLon):
    rect = self.sceneRect()
    topLeft = self.getLatLonFromXY(self.sceneRect().topLeft())
    bottomRight = self.getLatLonFromXY(self.sceneRect().bottomRight())
    return ( latLon[0] < topLeft[0] and  latLon[1] > topLeft[1]
             and latLon[0] > bottomRight[0] and  latLon[1] < bottomRight[1] )

  def getVisibleSceneLatLonCenter(self):
    return self.getLatLonFromXY(self.sceneRect().center())

  def isSmallerThanDemTile(self):
    '''
    return True if the visible map covers less than 1° x 1°
    '''
    degPerPixel = 360 / (2**self.zoom * self.getTileResolution())
    lat = self.getVisibleSceneLatLonCenter()[0]
    return ( self.sceneRect().width() * degPerPixel < 1
             and self.sceneRect().height() * degPerPixel
                 * math.cos(math.radians(lat)) < 1 )

  def getZoom(self):
    return self.zoom

  def getTileResolution(self):
    return self.mapTiles.getTileResolution()

  def getZoomLimits(self):
    return (self.mapTiles.getMinZoom(), self.mapTiles.getMaxZoom())
