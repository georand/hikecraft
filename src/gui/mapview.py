# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from math import pow as math_pow, log as math_log, floor as math_floor
from html import escape as html_escape

from PySide6.QtWidgets import (QApplication, QGraphicsView, QGraphicsScene,
                               QGraphicsRectItem, QMenu,  )
from PySide6.QtCore    import (Slot, Signal, QRect, QSize, QPoint, QPointF)
from PySide6.QtGui import QPainter, QAction, QCursor
from PySide6.QtCore import Qt

from PySide6.QtWidgets import (QApplication, QGraphicsScene,
                               QGraphicsView, QLabel, QToolTip)
from PySide6.QtGui import QPen, QBrush, QColor, QTransform
from PySide6.QtCore import (Qt, QEvent, QPoint, QPointF, QLineF, QTimer)

from utils import common
from settings import *
from gui.mapscene import MapScene
from gui.dialogs import RenameDialog
from gui.mapitems import (MarkerBase, Marker, MarkerStart, MarkerEnd,
                          Line, ExtendingLine)
from geo.credits import getCredits
from geo.geotools import latLonBoxToZoom, getMapScale

itemTypeMap = {"MarkerBase": MarkerBase, "Marker": Marker,
               "MarkerStart": MarkerStart,"MarkerEnd": MarkerEnd,
               "Line": Line,}

class MapView(QGraphicsView):
  updateStatusBarLatLonZoom = Signal(object, object)
  def __init__(self, parent = None):
    super(MapView, self).__init__(parent=parent)

    self.initializeActions()
    self.mainWindow = self.parent()

    self.mapScene = MapScene(self.mainWindow.mapTiles,
                             self.mainWindow.getConfigValue('zoom'),
                             self.mainWindow.getConfigValue('center')[0],
                             self.mainWindow.getConfigValue('center')[1],
                             parent = self)

    self.setScene(self.mapScene)
    self.setRenderHint(QPainter.Antialiasing)
    self.setRenderHint(QPainter.SmoothPixmapTransform)
    self.setAlignment(Qt.AlignCenter | Qt.AlignVCenter)
    self.setMinimumSize(QSize(256, 256))

    self.setMouseTracking(True)

    self.deltaWheel = 0
    self.wheelTimer = QTimer(self)
    self.wheelTimer.setSingleShot(True)
    self.wheelTimer.timeout.connect(self.onMouseWheelStopped)

    self.extendingLine = None
    self.dragStartPos = None
    self.drawingLine = False

    self.contextMenuItem = None

    self.scaleLegendLine = None
    self.scaleLegendLabel = QLabel(parent=self)
    self.scaleLegendLabel.setStyleSheet(f"color:black;")
    self.scaleLegendLabel.setAttribute(Qt.WA_TransparentForMouseEvents)

    self.attributionLabel = QLabel(parent=self)
    self.attributionLabel.setStyleSheet(
      "color:black; background-color:rgba(255,255,255,180);"
      "font-size:7pt; padding:2px;")
    self.attributionLabel.setAttribute(Qt.WA_TransparentForMouseEvents)
    self.updateAttribution()

    # the scale depends on the latitude
    self.scene().sceneRectChanged.connect(lambda: self.updateScaleLegend())

  def paintEvent(self, event):
    super().paintEvent(event)

    painter = QPainter(self.viewport())
    pen = QPen(Qt.black, 3)
    painter.setPen(pen)

    # draw the scale line
    line = self.scaleLegendLine
    painter.drawLine(line)

    # add markers along the scale line
    # (5 intervals, to get round values for scales starting with 1, 2 or 5)
    for i in range(6):
      x = line.p1().x() + i*line.length()/5
      l = QLineF(x, line.p1().y(), x, line.p1().y()-10)
      painter.drawLine(l)

  def displayTrackMarker(self, marker):
    if not self.scene().latLonVisible(marker.latLon):
      self.displayTrack(marker.trackID)

  def displayTrack(self, trackID, relativeToCurrentScene=True):
    """
    Display tracks corresponding to the ID

    :param tracKID: a trackID or a list of trackID
    :param relativeToCurrentScene: if True, try to keep the same zoom
                                   and  the same visible area
    """

    zoomLimits = self.scene().getZoomLimits()

    if not isinstance(trackID, list):
      trackID = [trackID]

    latLon0 = [-360, 360]
    latLon1 =  [360, -360]
    for t in trackID:
      metrics = self.mainWindow.getTrackMetrics(t)
      latLon0 = [max(latLon0[0], metrics['maxLat']),
                 min(latLon0[1], metrics['minLon']) ]
      latLon1 = [min(latLon1[0], metrics['minLat']),
                 max(latLon1[1], metrics['maxLon']) ]

    if relativeToCurrentScene:
      if ( self.scene().latLonVisible(latLon0)
           and self.scene().latLonVisible(latLon1) ):
        # do not change zoom or visible area
        return
      else:
        # do not zoomIn
        zoomLimits=(zoomLimits[0], self.scene().zoom)

    zoom = latLonBoxToZoom( [latLon0, latLon1],
                            pixelBox=[self.width(), self.height()],
                            tileDim=self.scene().getTileResolution(),
                            zoomLimits=zoomLimits )
    center = [(latLon0[0] + latLon1[0] ) /2 , (latLon0[1] + latLon1[1] ) /2]
    self.scene().initialize(zoom, center)
    self.updateScaleLegend()
    self.updateStatusBar()

  def focusOutEvent(self, event):
    self.mousePos = self.getMouseScenePos()

  def resizeEvent(self, event):
    QGraphicsView.resizeEvent(self, event)
    self.scene().resizeRect(event.size())
    self.updateScaleLegend()
    self.updateAttribution()

  def viewportEvent(self, event):
    if event.type() == QEvent.ToolTip:
      self.displayItemName(event)
      return True
    return super().viewportEvent(event)

  def displayItemName(self, event):
    # display the name of the point or track under the mouse
    item = None
    if not self.extendingLine:
      item = self.getNearbyItem('MarkerBase') or self.getNearbyItem('Line')
    name = self.mainWindow.tracks.getItemName(item) if item else None
    if not name:
      QToolTip.hideText()
      return
    # hide the name when the mouse leaves this area
    size = self.mainWindow.getConfigValue('markerWidth') + 4
    area = QRect(0, 0, size, size)
    area.moveCenter(event.pos())
    # one line, and no interpretation of the HTML tags
    text = f"<p style='white-space:pre'>{html_escape(name)}</p>"
    QToolTip.showText(event.globalPos(), text, self.viewport(), area)

  def mousePressEvent(self, event):
    marker = self.getNearbyItem('MarkerBase')
    line = self.getNearbyItem('Line')
    if not self.extendingLine and not marker and not line:
      # keep the origin of the drag for later map scroll (mouseMoveEvent)
      self.dragStartPos = event.position()
    elif self.extendingLine and event.button() == Qt.LeftButton:
      self.extendTrack()
    else:
      super().mousePressEvent(event)

  def mouseDoubleClickEvent(self, event):
    mousePos = self.mapToScene(event.position().x(), event.position().y())
    marker = self.getItemAt(mousePos, 'MarkerBase')
    if event.buttons() == Qt.LeftButton:
      if self.extendingLine:
        self.extendTrack()
      elif not marker:
        marker = MarkerStart(mousePos)
        self.mainWindow.trackCreate.emit(marker)
      elif (isinstance(marker, MarkerStart) or isinstance(marker, MarkerEnd)):
        self.onStartExtendTrack()
      else:
        super().mouseDoubleClickEvent(event)
    else:
      super().mouseDoubleClickEvent(event)

  def mouseReleaseEvent(self, event):
    self.dragStartPos = None
    super().mouseReleaseEvent(event)

  def mouseMoveEvent(self, event):
    self.updateStatusBar()
    if event.buttons() == Qt.LeftButton and self.dragStartPos:
      # scroll the map and prepare for further scroll
      delta = self.dragStartPos - event.position()
      self.scene().translateRect(delta)
      self.dragStartPos = event.position()
    elif self.extendingLine :
      # move line extremity
      mousePos = self.mapToScene(event.position().x(), event.position().y())
      self.extendingLine.setLine(QLineF(self.extendingLine.line().p1(),
                                        mousePos))
      # scroll map if close to a border
      mousePos = event.position()
      if mousePos.x() < BORDER_SCROLL:
        self.scene().translateRect(QPointF(-BORDER_SCROLL,0))
      elif self.rect().width() - mousePos.x() < BORDER_SCROLL:
        self.scene().translateRect(QPointF(BORDER_SCROLL,0))
      elif mousePos.y() < BORDER_SCROLL:
        self.scene().translateRect(QPointF(0,-BORDER_SCROLL))
      elif self.rect().height() - mousePos.y() < BORDER_SCROLL:
        self.scene().translateRect(QPointF(0,BORDER_SCROLL))

    super().mouseMoveEvent(event)

  def wheelEvent(self, event):
    # if event.source() == Qt.MouseEventNotSynthesized:
    self.wheelTimer.start(100)
    self.deltaWheel += event.angleDelta().y()
    super().wheelEvent(event)

  def onMouseWheelStopped(self):
    if self.deltaWheel != 0:
      deltaZoom = self.deltaWheel/abs(self.deltaWheel)
      if deltaZoom > 0:
        self.onMouseZoomIn()
      else:
        self.onMouseZoomOut()
      self.deltaWheel = 0

  def keyPressEvent(self, event):
    key = event.key()
    shift = 8 if event.modifiers() != Qt.ControlModifier else 64

    if key == Qt.Key_Left:
      self.scene().translateRect(QPointF(-shift, 0))
    elif key == Qt.Key_Right:
      self.scene().translateRect(QPointF(shift, 0))
    elif key == Qt.Key_Up:
      self.scene().translateRect(QPointF(0, -shift))
    elif key == Qt.Key_Down:
      self.scene().translateRect(QPointF(0, shift))
    elif key in [Qt.Key_Plus, Qt.Key_Greater]:
      self.changeZoom(1, useMousePos=False)
    elif key in [Qt.Key_Minus, Qt.Key_Less]:
      self.changeZoom(-1, useMousePos=False)
    elif key == Qt.Key_E:
      self.onStartExtendTrack()
    elif key == Qt.Key_I:
      self.onInsertMarker()
    elif key == Qt.Key_R:
      self.onRemoveMarker()
    elif key == Qt.Key_T:
      self.test()
    elif key == Qt.Key_Delete:
      self.onRemoveMarker()
    elif key == Qt.Key_Escape:
      if self.extendingLine:
        self.stopExtendingTrack()
    else:
      super().keyPressEvent(event)

  def onStartExtendTrack(self):
    if not self.extendingLine:
      if self.contextMenuItem:
        marker = self.contextMenuItem
      else:
        marker = self.getNearbyItem('MarkerBase')
      if marker and ( isinstance(marker, MarkerStart)
                      or isinstance(marker, MarkerEnd)) :
        self.mainWindow.itemSelect.emit(marker)
        pos = marker.sceneBoundingRect().center()
        self.extendingLine = ExtendingLine(pos, self.getMouseScenePos(), 0)
        self.scene().addItem(self.extendingLine)
    else:
      self.stopExtendingTrack()
      return

  def onInvertTrack(self):
    if self.contextMenuItem:
      item = self.contextMenuItem
    else:
      item = self.getNearbyItem()
    if item:
      self.mainWindow.trackInvert.emit(item.trackID)

  def onSplitTrack(self):
    if self.contextMenuItem:
      item = self.contextMenuItem
    else:
      item = self.getNearbyItem()
    if item:
      self.mainWindow.trackSplit.emit(item)

  def onRenameTrack(self):
    item = self.contextMenuItem
    if item:
      tracks = self.mainWindow.tracks
      title = "Rename point" if tracks.isPoint(item.trackID) else "Rename track"
      dlg = RenameDialog(title, tracks.getName(item.trackID), parent=self)
      if dlg.exec() and dlg.getName():
        self.mainWindow.trackRename.emit(item.trackID, dlg.getName())

  def onDeleteTrack(self):
    if self.contextMenuItem:
      item = self.contextMenuItem
    else:
      item = self.getNearbyItem()
    if item:
      self.mainWindow.itemSelect.emit(item)
      self.mainWindow.trackDelete.emit(item.trackID)

  def onInsertMarker(self):
    if self.contextMenuItem:
      item = self.contextMenuItem
    else:
      item = self.getNearbyItem()
    if item:
      self.mainWindow.markerInsert.emit(item)

  def onRemoveMarker(self):
    self.stopExtendingTrack()
    if self.contextMenuItem:
      item = self.contextMenuItem
    else:
      #item = self.getNearbyItem()
      item = self.mainWindow.currentMarker
    if item and isinstance(item, MarkerBase):
      self.mainWindow.markerRemove.emit(item)

  def onMouseZoomIn(self):
    self.changeZoom(1)

  def onMouseZoomOut(self):
    self.changeZoom(-1)

  def onCopyCoordinates(self):
    latLon = self.scene().getLatLonFromXY(self.getMouseScenePos())
    QApplication.clipboard().setText(f"{latLon[0]:.6f}, {latLon[1]:.6f}")

  def contextMenuEvent(self, event):
    if self.extendingLine:
      self.stopExtendingTrack()
      event.ignore()
      return

    marker = self.getNearbyItem('MarkerBase')
    line = self.getNearbyItem('Line')
    self.contextMenuItem = self.getNearbyItem()

    contextMenu = QMenu(self)

    if self.contextMenuItem:
      isPoint = self.mainWindow.tracks.isPoint(self.contextMenuItem.trackID)
      self.actionRename.setText("Re&name point" if isPoint
                                else "Re&name track")

    if marker:
      contextMenu.addAction(self.actionExtend)
      self.actionExtend.setEnabled(not isinstance(marker, Marker))
      contextMenu.addAction(self.actionInsert)
      contextMenu.addAction(self.actionRemove)
      contextMenu.addSeparator()
      contextMenu.addAction(self.actionInvert)
      contextMenu.addAction(self.actionSplit)
      self.actionSplit.setEnabled(isinstance(marker, Marker))
      contextMenu.addAction(self.actionRename)
      contextMenu.addAction(self.actionDelete)
    elif line:
      contextMenu.addAction(self.actionInsert)
      contextMenu.addSeparator()
      contextMenu.addAction(self.actionInvert)
      contextMenu.addAction(self.actionSplit)
      contextMenu.addAction(self.actionRename)
      contextMenu.addAction(self.actionDelete)
    else:
      contextMenu.addAction(self.actionZoomIn)
      contextMenu.addAction(self.actionZoomOut)
      contextMenu.addAction(self.actionCopyCoordinates)
      # event.ignore()
      # return

    self.mainWindow.itemSelect.emit(self.contextMenuItem)

    contextMenu.exec(event.globalPos())

    self.contextMenuItem = None

  def initializeActions(self):
    self.actionZoomIn = QAction("Zoom &In", self)
    self.actionZoomIn.triggered.connect(self.onMouseZoomIn)
    self.actionZoomOut = QAction("Zoom &Out", self)
    self.actionZoomOut.triggered.connect(self.onMouseZoomOut)
    self.actionCopyCoordinates = QAction("&Copy coordinates", self)
    self.actionCopyCoordinates.triggered.connect(self.onCopyCoordinates)

    self.actionExtend = QAction("&Extend track", self)
    self.actionExtend.triggered.connect(self.onStartExtendTrack)
    self.actionInsert = QAction("&Insert point", self)
    self.actionInsert.triggered.connect(self.onInsertMarker)
    self.actionRemove = QAction("&Remove point", self)
    self.actionRemove.triggered.connect(self.onRemoveMarker)
    self.actionInvert = QAction("In&vert track", self)
    self.actionInvert.triggered.connect(self.onInvertTrack)
    self.actionSplit = QAction("&Split track", self)
    self.actionSplit.triggered.connect(self.onSplitTrack)
    self.actionRename = QAction("Re&name track", self)
    self.actionRename.triggered.connect(self.onRenameTrack)
    self.actionDelete = QAction("&Delete track", self)
    self.actionDelete.triggered.connect(self.onDeleteTrack)

  def extendTrack(self):
    marker = self.getNearbyItem('MarkerBase')
    origMarker = self.getItemAt(self.extendingLine.p1(), 'MarkerBase')
    if not marker:
      # add a marker while extending path
      self.mainWindow.trackExtend.emit(origMarker, self.extendingLine.p2())
      # go on drawing path
      mousePos = self.getMouseScenePos()
      self.extendingLine.setPoints(mousePos, mousePos)
    elif marker.trackID != origMarker.trackID:
      if ( isinstance(marker, MarkerStart)
           or isinstance(marker, MarkerEnd) ):
        self.mainWindow.trackJoin.emit(origMarker, marker)
        self.stopExtendingTrack()

  def stopExtendingTrack(self):
    if self.extendingLine:
      self.scene().removeItem(self.extendingLine)
      self.extendingLine = None

  def changeZoom(self, delta, useMousePos=True):
    self.stopExtendingTrack()
    if useMousePos:
      self.scene().changeZoom(delta, self.getMouseScenePos())
    else:
      self.scene().changeZoom(delta)
    self.updateStatusBar()
    self.updateScaleLegend()

  def getItemAt(self, pos, itemType='MarkerBase'):
    '''
    return the item at mouse position, whose class is itemType
    '''
    for item in self.scene().items(pos):
       if isinstance(item, itemTypeMap.get(itemType)):
         return item
    return None

  def getNearbyItem(self, itemType=None):
    '''
    return the closest item whithin a given range, whose class is itemType
    itemType can be any key of dict itemTypeMap or a list of keys
    if itemType is None all the itemTypeMap keys are search for
    '''
    r = self.mainWindow.getConfigValue('markerWidth')
    mousePos = self.getMouseScenePos()
    rect = QRect(mousePos.x() - r/2, mousePos.y() - r/2, r, r)
    items = self.scene().items(rect, Qt.IntersectsItemShape)
    if not items:
      return None

    def dist(item):
      center = item.mapToScene(item.boundingRect().center())
      dx = center.x() - mousePos.x()
      dy = center.y() - mousePos.y()
      return dx*dx + dy*dy

    if itemType is None:
      itemType = itemTypeMap.keys()
    elif not isinstance(itemType, list):
      itemType = [itemType]

    for i in sorted(items, key=dist):
      for t in itemType:
        if isinstance(i, itemTypeMap[t]):
          return i

    return None

  def getMouseScenePos(self):
    return self.mapToScene(self.mapFromGlobal(QCursor.pos()))

  def updateScaleLegend(self):
    '''
    compute the best scale representation based on the image m/px scale
    '''
    latLon = self.scene().getVisibleSceneLatLonCenter()
    zoom = self.scene().getZoom()
    scales = getMapScale(latLon, zoom,
                         tileDim=self.scene().getTileResolution())
    meterPerPixel = scales['meterPerPixel']
    # closest value to 1/10 of the width, among 1, 2, 5, 10, 20, 50...
    targetedMeters = self.rect().width() / 10 * meterPerPixel
    power = math_pow(10, math_floor(math_log(targetedMeters, 10)))
    scaleInMeters = min((step * power for step in (1, 2, 5, 10)),
                        key=lambda m: abs(math_log(m / targetedMeters)))
    scaleInPixels = round(scaleInMeters / meterPerPixel)

    p2 = QPointF(self.rect().width()-20, self.rect().height()-20)
    p1 = QPointF(p2.x() - scaleInPixels,  p2.y())
    self.scaleLegendLine = QLineF(p1, p2)

    if scaleInMeters < 1000:
      text = f'{scaleInMeters:g} m'
    else:
      text = f'{scaleInMeters/1000:g} km'
    self.scaleLegendLabel.setText(text)
    self.scaleLegendLabel.adjustSize()
    rect = self.scaleLegendLabel.rect()
    self.scaleLegendLabel.move(p2.x() - rect.width(),
                               p2.y() - rect.height() - 10)
    self.viewport().update()

  def updateAttribution(self):
    '''
    display the map and elevation credits in the bottom left corner
    '''
    self.attributionLabel.setText(getCredits())
    self.attributionLabel.adjustSize()
    self.attributionLabel.move(
      5, self.rect().height() - self.attributionLabel.height() - 5)

  def updateStatusBar(self):
    latLon = self.scene().getLatLonFromXY(self.getMouseScenePos())
    zoom = self.scene().zoom
    self.updateStatusBarLatLonZoom.emit(zoom, latLon)

  def test(self):
    marker = MarkerStart(self.scene().getXYFromLatLon(
      self.mainWindow.getConfigValue('center')))
    self.mainWindow.trackCreate.emit(marker)
