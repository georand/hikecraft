# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from PySide6.QtWidgets import (QGraphicsItem, QGraphicsEllipseItem,
                               QGraphicsRectItem, QGraphicsRectItem,
                               QGraphicsLineItem)
from PySide6.QtGui import QPen, QBrush, QColor, QPolygonF
from PySide6.QtCore import (Qt, Slot, Signal, QCoreApplication, QObject,
                            QRectF, QLineF, QPointF, QSizeF, )

from utils import common
from settings import *

class ExtendingLine (QGraphicsLineItem):
  def __init__(self, p1, p2, trackID):
    super().__init__(QLineF(p1, p2))
    self.mainWindow = QCoreApplication.instance().mainWindow
    self.update()

  def update(self):
    color = self.mainWindow.getConfigValue('selectedTrackColor')
    pen = QPen(color)
    pen.setWidth(self.mainWindow.getConfigValue('TrackWidth'))
    self.setPen(pen)
    super().update()

  def p1(self):
    return self.line().p1()

  def p2(self):
    return self.line().p2()

  def setPoints(self, p1, p2):
    self.setLine(QLineF(p1, p2))

class Line(QGraphicsLineItem):
  def __init__(self, p1, p2, trackID):
    super().__init__(QLineF(p1, p2))

    self.mainWindow = QCoreApplication.instance().mainWindow

    self.trackID = trackID
    self.trackSelected = True
    self.update()

  def update(self):
    if self.trackSelected:
      color = self.mainWindow.getConfigValue('selectedTrackColor')
    else:
      color = self.mainWindow.getConfigValue('unselectedTrackColor')

    pen = QPen(color)
    pen.setWidth(self.mainWindow.getConfigValue('TrackWidth'))
    self.setPen(pen)
    super().update()

  def select(self, trackSelected):
    self.trackSelected = trackSelected
    self.update()

  @Slot()
  def mousePressEvent(self, event):
    self.mainWindow.itemSelect.emit(self)
    super().mousePressEvent(event)

  def setColor(self, color):
    self.color = color

  def p1(self):
    return self.line().p1()

  def p2(self):
    return self.line().p2()

  def setPoints(self, p1, p2):
    self.setLine(QLineF(p1, p2))

  def invert(self):
    self.setLine(QLineF(self.line().p2(), self.line().p1()))

  def isTrackSelected(self):
    return self.trackSelected

class MarkerBase():
  def __init__(self, pos, trackID):
    # data={'lon':lon, 'lat':lat, 'name':name, 'ele':ele, 'time':time}

    self.mainWindow = QCoreApplication.instance().mainWindow

    size = self.mainWindow.getConfigValue('MarkerWidth')
    self.initRect = QRectF(pos.x()-size/2, pos.y()-size/2, size, size)

    self.trackID = trackID
    self.latLon = [0, 0]
    self.name=''
    self.ele = 0  # elevation
    self.time = 0 # walk time from previous point
    self.dist = 0   # distance from previous point
    self.markerSelected = True
    self.trackSelected = True

  def copyData(self, marker):
    self.trackID = marker.trackID
    self.latLon = marker.latLon
    self.name = marker.name
    self.ele = marker.ele
    self.time = marker.time
    self.dist = marker.dist
    self.markerSelected = marker.markerSelected
    self.trackSelected = marker.trackSelected

  def setData(self, data):
    if data:
      self.latLon = [data['lat'],data['lon']]
      self.name = data['name']
      if data['ele'] is not None: # else keep the DEM elevation
        self.ele = data['ele']
      self.time = data['time']

  def update(self):
    color1 = QColor(self.mainWindow.getConfigValue('unselectedTrackColor'))
    color2 = QColor(self.mainWindow.getConfigValue('selectedTrackColor'))
    # a selected single point looks like a selected track, the contour is only
    # needed to distinguish the selected point from the others in a track
    isPoint = self.mainWindow.tracks.getNbTrackPoints(self.trackID) == 1
    if self.markerSelected and not isPoint:
      self.setBrush(color1)
      self.setPen(color2)
    else:
      if self.trackSelected:
        self.setBrush(color2)
        self.setPen(color2)
      else:
        self.setBrush(color1)
        self.setPen(color1)

    size = self.mainWindow.getConfigValue('MarkerWidth')
    rect = self.rect()
    if rect.width() != size:
      self.setRect( QRectF(rect.center().x()-size/2, rect.center().y()-size/2,
                           size, size) )
    super().update()

  def select(self, marker=True, track = None):
    self.markerSelected = marker
    if track is not None:
      self.trackSelected = track
    self.update()

  def isTrackSelected(self):
    return self.trackSelected

  def isMarkerSelected(self):
    return self.markerSelected

  def center(self):
    return self.sceneBoundingRect().center()

  def moveTo(self, x, y):
    rect = self.rect()
    rect.moveTo(x - rect.width()/2, y - rect.height()/2)
    self.setRect(rect)
    self.mainWindow.markerMoved.emit(self)

  def isTrackSelected(self):
    return self.trackSelected

  @Slot()
  def mousePressEvent(self, event):
    self.setCursor(Qt.ClosedHandCursor)
    self.mainWindow.itemSelect.emit(self)
    super().mousePressEvent(event)

  @Slot()
  def mouseDoubleClickEvent(self, event):
    super().mouseDoubleClickEvent(event)

  @Slot()
  def mouseMoveEvent(self, event):
    self.mainWindow.markerMoved.emit(self)
    super().mouseMoveEvent(event)

  @Slot()
  def mouseReleaseEvent(self, event):
    self.setCursor(Qt.PointingHandCursor)
    rect = self.rect()
    if self.pos().x() or self.pos().y():
      self.setRect(rect.x() + self.pos().x(),
                   rect.y() + self.pos().y(),
                   rect.width(), rect.height())
      self.setPos(0,0)
      self.mainWindow.markerChanged.emit(self)
    super().mouseReleaseEvent(event)

  @Slot()
  def hoverEnterEvent(self, event):
    self.setCursor(Qt.PointingHandCursor)
    super().hoverEnterEvent(event)

  @Slot()
  def hoverLeaveEvent(self, event):
    self.setCursor(Qt.ArrowCursor)
    super().hoverLeaveEvent(event)

class Marker(MarkerBase, QGraphicsEllipseItem):
  def __init__(self, pos, trackID=None):
    MarkerBase.__init__(self, pos, trackID)
    size = self.mainWindow.getConfigValue('MarkerWidth')
    QGraphicsEllipseItem.__init__(self, self.initRect)
    self.setAcceptHoverEvents(True)
    self.setZValue(10)
    self.setFlag(QGraphicsItem.ItemIsMovable)
    self.update()

  @classmethod
  def fromMarker(cls, marker):
    newMarker = cls(marker.rect().center())
    newMarker.copyData(marker)
    return newMarker

class MarkerStart(MarkerBase, QGraphicsRectItem):
  def __init__(self, pos, trackID=None):
    MarkerBase.__init__(self, pos, trackID)
    QGraphicsRectItem.__init__(self, self.initRect)
    self.setAcceptHoverEvents(True)
    self.setZValue(10)
    self.setFlag(QGraphicsItem.ItemIsMovable)
    self.update()

  @classmethod
  def fromMarker(cls, marker):
    newMarker = cls(marker.rect().center())
    newMarker.copyData(marker)
    return newMarker

class MarkerEnd(MarkerBase, QGraphicsEllipseItem):
  def __init__(self, pos, trackID=None):
    MarkerBase.__init__(self, pos, trackID)
    QGraphicsEllipseItem.__init__(self, self.initRect)
    self.setAcceptHoverEvents(True)
    self.setZValue(10)
    self.setFlag(QGraphicsItem.ItemIsMovable)
    self.update()

  @classmethod
  def fromMarker(cls, marker):
    newMarker = cls(marker.rect().center())
    newMarker.copyData(marker)
    return newMarker
