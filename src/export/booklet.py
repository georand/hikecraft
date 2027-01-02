# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from math import floor as math_floor

from PySide6.QtCore import (Qt, Signal, QObject, QTimer, Slot, QPoint,
                            QPointF, QRect, QRectF, )
from PySide6.QtGui import (QPdfWriter, QPageSize, QPageLayout,
                           QPainter, QColor, QPalette, QBrush, QPen, QFont,
                           QFontMetrics, QPolygon, QPixmap, QCursor,
                           QTextDocument, QPainterPath, QFontMetricsF)
from PySide6.QtWidgets import ( QApplication, QDialog, QDialogButtonBox,
                                QProgressBar, QVBoxLayout)

from utils import common
from settings import *
from utils.download import Cache
from geo.credits import getCredits
from geo.profile import (Profile, computeTextSize, getDistLabels,
                         triangle, )
from geo.geotools import (getMapTileIdFromlatLon, getLatLonFromMapTileId,
                      latLonBoxToZoom, getMapScale, formatHikingTime, )

class BookletDialog(QDialog):
  def __init__(self, mapTiles, demTiles, tracks, filename,
               selectedTrackIds=None, parent=None):

    super().__init__(parent)

    self.setWindowTitle(TEXT_BOOKLET_TITLE)

    layout = QVBoxLayout()
    self.progressBar = QProgressBar()
    self.progressBar.setRange(0, 100)
    buttonBox = QDialogButtonBox(QDialogButtonBox.Cancel)
    buttonBox.rejected.connect(self.reject)
    layout.addWidget(self.progressBar)
    layout.addWidget(buttonBox)
    self.setLayout(layout)

    # give another chance to the tiles that recently failed
    mapTiles.failures.clear(onlyTemporary=True)
    demTiles.failures.clear(onlyTemporary=True)

    self.booklet = Booklet(mapTiles, demTiles, tracks)
    self.booklet.initBooklet(filename, selectedTrackIds)
    self.booklet.finished.connect(self.accept)
    self.booklet.progress.connect(self.updateProgress)

  def exec(self):
    QApplication.setOverrideCursor(QCursor(Qt.WaitCursor))
    # start once the dialog is displayed
    QTimer.singleShot(0, self.booklet.start)
    result = super().exec()
    # finished, or canceled by any mean (button, escape key, window closed)
    self.booklet.stop()
    QApplication.restoreOverrideCursor()
    return result

  @Slot(float)
  def updateProgress(self, value):
    self.progressBar.setValue(value)

class Booklet(QObject):
  '''
  Print one page per track.
  Everything runs in the GUI thread (required by QPixmap): each page is painted
  once all its tiles have been received, or have definitively failed
  '''
  finished = Signal()
  progress = Signal(float)
  def __init__(self, mapTiles, demTiles, tracks):
    super().__init__()

    self.mapTiles = mapTiles
    self.demTiles = demTiles
    self.tracks = tracks

    # tiles the current page is waiting for
    self.missingMapTiles = set()
    self.missingDemTiles = set()
    self.nbPageTiles = 0
    self.pixmaps = {} # map tiles of the current page
    self.selectedTrackIds = None
    self.running = False

    self.font = QFont()
    self.font.setPointSize(11)
    self.painter = QPainter()

  def initBooklet(self, filename, selectedTrackIds=None, pageSizeId=QPageSize.A4,
                    pageDefinition=150):
    '''
    definition in dpi
    '''

    if  selectedTrackIds is not None:
      if isinstance(selectedTrackIds, list):
        self.selectedTrackIds = selectedTrackIds
      else:
        self.selectedTrackIds=[selectedTrackIds]
    else:
      self.selectedTrackIds = self.tracks.getTrackIds(True)

    self.pdfWriter = QPdfWriter(filename)
    self.pdfWriter.setPageSize(pageSizeId)
    self.pdfWriter.setResolution(pageDefinition)
    self.pdfWriter.setPageOrientation(QPageLayout.Portrait)

    #compute the dimension of each element in the page

    # better than paint.viewport() in case of orientation change
    paintRect = self.pdfWriter.pageLayout().paintRectPixels(
      self.pdfWriter.resolution())
    paintRect.moveTo(0,0)

    self.spacer = paintRect.width() * 0.02
    titleHeight = paintRect.height() * 1/30
    # mention of the application at the bottom of each page
    self.footer = QTextDocument()
    self.footer.documentLayout().setPaintDevice(self.pdfWriter)
    font = QFont()
    font.setPointSize(7)
    self.footer.setDefaultFont(font)
    self.footer.setDocumentMargin(0)
    self.footer.setDefaultStyleSheet("a {color:black; text-decoration:none;}")
    # black, whatever the theme of the application
    self.footer.setHtml(f"<font color='black'>{TEXT_BOOKLET_FOOTER}</font>")
    footerHeight = self.footer.size().height() + self.spacer/2
    height = paintRect.height() - footerHeight
    mapHeight = paintRect.height() * 4/5 - footerHeight
    profileWidth = paintRect.width() * 3/4

    self.rectTitle = QRect(0,0, paintRect.width(), titleHeight)
    self.rectMap = QRect(0, titleHeight+self.spacer, paintRect.width(), mapHeight)
    self.rectProfile = QRect(paintRect.width()-profileWidth,
                             mapHeight+titleHeight+2*self.spacer,
                             profileWidth,
                             height-mapHeight-titleHeight-2*self.spacer)
    self.rectSummary = QRect(0,
                             mapHeight+titleHeight+2*self.spacer,
                             paintRect.width()-profileWidth-self.spacer,
                             height-mapHeight-titleHeight-2*self.spacer)

    self.footerPos = QPoint((paintRect.width() - self.footer.idealWidth()) / 2,
                            paintRect.height() - self.footer.size().height())

    self.totalPages = len(self.selectedTrackIds)
    self.pageNum = 0

  def start(self):
    self.running = True
    self.mapTiles.tileReceived.connect(self.onNewMapTile)
    self.demTiles.tileReceived.connect(self.onNewDemTile)
    self.preparePage()

  def stop(self):
    if not self.running:
      return
    self.running = False
    self.mapTiles.tileReceived.disconnect(self.onNewMapTile)
    self.demTiles.tileReceived.disconnect(self.onNewDemTile)
    if self.painter.isActive():
      self.painter.end()

  def preparePage(self):
    # request the tiles of the current page
    if self.pageNum >= self.totalPages:
      self.stop()
      self.finished.emit()
      return

    trackId = self.selectedTrackIds[self.pageNum]
    self.computeMapTiles(self.tracks.getTrackMetrics(trackId), self.rectMap)

    self.pixmaps = {}
    self.missingMapTiles = set()
    for x in range(self.TLTile[0], self.BRTile[0]):
      for y in range (self.TLTile[1], self.BRTile[1]):
        tileID = (x, y, self.zoom)
        # getTile also protects the tile from the next memory flush
        tile = self.mapTiles.getTile(tileID)
        if tile and tile['pixmap']:
          self.pixmaps[tileID] = tile['pixmap']
        else:
          self.missingMapTiles.add(tileID)

    self.missingDemTiles = set()
    for m in self.tracks.getMarkers(trackId):
      tileID = (math_floor(m.latLon[0]), math_floor(m.latLon[1]))
      tile = self.demTiles.tiles.get(tileID)
      if not tile or tile['data'] is None:
        self.missingDemTiles.add(tileID)

    self.nbPageTiles = len(self.missingMapTiles) + len(self.missingDemTiles)
    if not self.nbPageTiles:
      QTimer.singleShot(0, self.printPage)
      return
    # iterate on copies: a failed tile can be reported immediately
    mapTileIDs, demTileIDs = list(self.missingMapTiles), list(self.missingDemTiles)
    for tileID in mapTileIDs:
      self.mapTiles.downloadTile(tileID)
    for tileID in demTileIDs:
      self.demTiles.downloadTile(tileID)

  def printPage(self):
    if not self.running: # canceled in the meantime
      return

    if self.pageNum:
      self.pdfWriter.newPage()
    else:
      # the file is not modified before the first page is ready
      self.painter.begin(self.pdfWriter)
      self.painter.setFont(self.font)
      self.painter.setRenderHint(QPainter.TextAntialiasing)

    # get the metrics now that the elevations are up to date
    trackId = self.selectedTrackIds[self.pageNum]
    data = self.tracks.getTrackMetrics(trackId)
    markers = self.tracks.getMarkers(trackId)

    self.paintTitle(data, self.rectTitle)

    profile = Profile(markers, data, self.rectProfile.width() -self.spacer,
                      self.rectProfile.height(), self.font)
    self.paintProfile(data, profile, self.rectProfile)

    self.paintMap(markers, profile.curve['distMarkers'], self.rectMap)

    self.paintSummary(data, self.rectSummary)

    self.paintFooter()

    self.pageNum += 1
    self.progress.emit(self.pageNum / self.totalPages * 100)
    # let the GUI handle its events between two pages
    QTimer.singleShot(0, self.onPagePrinted)

  def onPagePrinted(self):
    if self.running:
      self.preparePage()

  def computeMapTiles(self, data, bbox):
    # compute the zoom and the range of tiles needed to display the track

    tileDim = self.mapTiles.getTileResolution()

    # Track lat/lon bounding box and center
    latLon0 = [data['maxLat'], data['minLon']]
    latLon1 = [data['minLat'], data['maxLon']]
    LatLonCenter = [(latLon0[0]+latLon1[0])/2, (latLon0[1]+latLon1[1])/2]

    self.zoom = latLonBoxToZoom( [latLon0, latLon1],
                                 pixelBox=[bbox.width(), bbox.height()],
                                 tileDim=tileDim,
                                 zoomLimits=[self.mapTiles.getMinZoom(),
                                             self.mapTiles.getMaxZoom()] )

    scale = getMapScale(LatLonCenter, self.zoom, tileDim)

    # map lat/lon bounding box (to fill the rect and a little more)
    delta = [bbox.height() * scale['latPerPixel'],
             bbox.width()  * scale['lonPerPixel']]
    latLon0 = [LatLonCenter[0] + delta[0]/2, LatLonCenter[1] - delta[1]/2]
    latLon1 = [LatLonCenter[0] - delta[0]/2, LatLonCenter[1] + delta[1]/2]

    # top-left and bottom-right tiles
    self.TLTile = getMapTileIdFromlatLon(latLon0, self.zoom)
    BRTile = getMapTileIdFromlatLon(latLon1, self.zoom)
    self.BRTile = (BRTile[0]+1, BRTile[1]+1, BRTile[2])

  def onNewMapTile(self, tileID, errorStatus):
    self.onNewTile(self.mapTiles, self.missingMapTiles, tileID, errorStatus)

  def onNewDemTile(self, tileID, errorStatus):
    self.onNewTile(self.demTiles, self.missingDemTiles, tileID, errorStatus)

  def onNewTile(self, tiles, missingTiles, tileID, errorStatus):
    if tileID not in missingTiles:
      return
    if errorStatus == 499: # download aborted
      tiles.downloadTile(tileID)
      return
    if errorStatus is not None and tiles.failures.willRetry(tileID):
      return

    # tile received, or skipped after a definitive failure
    missingTiles.remove(tileID)
    if tiles is self.mapTiles and errorStatus is None:
      self.pixmaps[tileID] = tiles.getPixmap(tileID)
    nbMissing = len(self.missingMapTiles) + len(self.missingDemTiles)
    pageProgress = 1 - nbMissing / self.nbPageTiles
    self.progress.emit((self.pageNum + pageProgress) / self.totalPages * 100)
    if not nbMissing:
      # printed later, once the elevations of the tracks have been updated
      QTimer.singleShot(0, self.printPage)

  def paintMap(self, markers, distMarkers, bbox):
    tileDim = self.mapTiles.getTileResolution()

    # the pixmap (to be cropped) on which the tile will bepainted
    pixmap = QPixmap((self.BRTile[0] - self.TLTile[0]) * tileDim,
                     (self.BRTile[1] - self.TLTile[1]) * tileDim)
    pixmap.fill(Qt.white) # the missing tiles are left blank
    pixPainter = QPainter(pixmap)

    # paint the tiles
    for x in range(self.TLTile[0], self.BRTile[0]):
      for y in range (self.TLTile[1], self.BRTile[1]):
        tilePM = self.pixmaps.get((x, y, self.zoom))
        if tilePM:
          pixPainter.drawPixmap((x - self.TLTile[0]) * tileDim,
                                (y - self.TLTile[1])*tileDim, tilePM)

    # draw the track
    TLLL = getLatLonFromMapTileId(self.TLTile)
    BRLL = getLatLonFromMapTileId(self.BRTile)
    pixPainter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    trackPoints = [] # close points all along the track
    for i, m in enumerate(markers):
      x = int( (m.latLon[1] - TLLL[1]) / (BRLL[1] - TLLL[1])
              * pixmap.width())
      y = int( (m.latLon[0] - TLLL[0]) / (BRLL[0] - TLLL[0])
              * pixmap.height())
      if i :
        pen = QPen(QColor(0,0,255), 3)
        pixPainter.setPen(pen)
        pixPainter.drawLine(x0, y0, x, y)
        n = max(abs(x - x0), abs(y - y0)) // 4 + 1
        trackPoints += [QPointF(x0 + (x - x0)*j/n, y0 + (y - y0)*j/n)
                        for j in range(n)]
      else:
        # start triangle
        pixPainter.setPen(Qt.transparent)
        pixPainter.setBrush(QColor(0, 0, 255))
        pixPainter.drawPolygon(triangle(x, y, 20))
        usedRects = [QRectF(x - 12, y - 14, 24, 24)]
        start = QPointF(x, y)
      x0, y0 = x, y
    # finnish square
    pixPainter.setPen(Qt.transparent)
    pixPainter.setBrush(QColor(0, 0, 255))
    s = 20
    pixPainter.drawRect(x-s/2, y-s/2, s, s)
    usedRects.append(QRectF(x-s/2, y-s/2, s, s))
    finish = QPointF(x, y)

    # part of the pixmap that fits the paint rectangle
    delta = [int(abs(bbox.width()  - pixmap.rect().width())),
             int(abs(bbox.height() - pixmap.rect().height()))]
    pixmapRect =  QRect(delta[0]/2, delta[1]/2,
                         pixmap.rect().width()  - 1*delta[0],
                         pixmap.rect().height() - 1*delta[1])

    # texts: (position of the symbol, space around it, text)
    if (finish - start).manhattanLength() < 20: # loop
      labels = [(finish, 15, TEXT_BOOKLET_START_FINISH)]
    else:
      labels = [(start, 15, TEXT_BOOKLET_START),
                (finish, 15, TEXT_BOOKLET_FINISH)]

    # draw the distance markers
    for m, text in zip(distMarkers, getDistLabels(distMarkers)):
      x = int( (m['lon'] - TLLL[1]) / (BRLL[1] - TLLL[1])
              * pixmap.width())
      y = int( (m['lat'] - TLLL[0]) / (BRLL[0] - TLLL[0])
              * pixmap.height())
      pixPainter.setPen(Qt.transparent)
      pixPainter.setBrush(QColor(0, 0, 255))
      s = 12
      pixPainter.drawEllipse(x-s/2, y-s/2, s, s)
      labels.append((QPointF(x, y), 9, text))
      usedRects.append(QRectF(x-s/2, y-s/2, s, s))
    self.paintLabels(pixPainter, labels, trackPoints, usedRects,
                     QRectF(pixmapRect))
    pixPainter.end()

    self.painter.drawPixmap(QPoint(bbox.x(),bbox.y()),pixmap, pixmapRect)
    self.paintAttribution(bbox)
    self.paintFrame(bbox)

  def paintLabels(self, painter, labels, trackPoints, usedRects, visibleRect):
    '''
    write a text beside each symbol, on the side with the most free space
    labels: list of (position of the symbol, space around it, text)
    usedRects: areas already used by the symbols
    '''
    font = QFont(self.font)
    font.setPixelSize(20)
    font.setBold(True)
    metrics = QFontMetricsF(font)
    for pos, space, label in labels:
      w, h = metrics.horizontalAdvance(label) + 4, metrics.capHeight() + 6
      bestScore = None
      # right, left, above, below, then the corners
      for dx, dy in ((1,0), (-1,0), (0,-1), (0,1),
                     (1,-1), (1,1), (-1,-1), (-1,1)):
        center = pos + QPointF(dx * (w/2 + space), dy * (h/2 + space))
        rect = QRectF(center.x() - w/2, center.y() - h/2, w, h)
        score = sum(1 for p in trackPoints if rect.contains(p))
        score += 1000 * sum(1 for r in usedRects if rect.intersects(r))
        if not visibleRect.contains(rect):
          score += 100000
        if bestScore is None or score < bestScore:
          bestScore, bestRect = score, rect
      usedRects.append(bestRect)

      # white outline, to be readable on the map
      path = QPainterPath()
      path.addText(bestRect.left() + 2, bestRect.bottom() - 3, font, label)
      painter.strokePath(path, QPen(Qt.white, 5, Qt.SolidLine, Qt.RoundCap,
                                    Qt.RoundJoin))
      painter.fillPath(path, QColor(0, 0, 255))

  def paintAttribution(self, bbox):
    # same credits as on the map view, in the bottom left corner
    text = getCredits()
    flags = Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWordWrap
    font = QFont()
    font.setPointSize(7)
    self.painter.setFont(font)
    rect = self.painter.fontMetrics().boundingRect(
      QRect(0, 0, bbox.width() - 16, bbox.height()), flags, text)
    rect = QRect(0, 0, rect.width() + 12, rect.height() + 6)
    rect.moveBottomLeft(QPoint(bbox.left() + 2, bbox.bottom() - 2))
    self.painter.fillRect(rect, QColor(255, 255, 255, 180))
    self.painter.setPen(QColor(0, 0, 0))
    self.painter.drawText(rect.adjusted(6, 3, -6, -3), flags, text)
    self.painter.setFont(self.font)

  def paintTitle(self, data, bbox):
    font = QFont()
    font.setPointSize(14)
    self.painter.setFont(font)
    self.painter.setPen(QPen(QColor(PROFILE_COLORS[1]), 1))
    s = f"{data['name']}"
    w, h = computeTextSize(font, s)
    pos = QPoint((bbox.left() + bbox.right() - w) / 2 ,
                 bbox.top() + h)
    self.painter.drawText(pos, s)
    self.painter.setFont(self.font)

    # pen = QPen(QColor(0,0,255),5)
    # self.painter.setPen(pen)
    # self.painter.setBrush(QColor(0, 255, 0))
    # self.painter.drawRect(bbox)
    # self.painter.setPen(QColor(0, 0, 0))

    # self.painter.drawText(100, 100, "this is another test")

  def paintProfile(self, data, profile, bbox):

    profile.drawProfile(self.painter, PROFILE_COLORS, data, bbox)
    self.paintFrame(bbox)

  def paintSummary(self, data, bbox):
    if data['totalDistance'] < 1000:
      sDist = f"{data['totalDistance']/1000:.1f}km"
    else:
      sDist = f"{data['totalDistance']/1000:.0f}km"
    sTime = formatHikingTime(data['totalTime'])
    sAscent = f"+{data['totalAscent']:.0f}m"
    sDescent = f"-{data['totalDescent']:.0f}m"

    sSpeed = f"{common.config.getValue('flatSpeed'):.1f}km/h"

    labels = "Total Distance:\nTotal Time:\nTotal Ascent:\nTotal Descent:\nFlat Speed:"
    values = "\n".join([sDist, sTime, sAscent, sDescent, sSpeed])

    metrics = self.painter.fontMetrics()
    space = metrics.horizontalAdvance(' ')
    self.painter.setPen(QPen(QColor(PROFILE_COLORS[1]), 1))

    # title on the first line
    font = QFont(self.font)
    font.setBold(True)
    self.painter.setFont(font)
    self.painter.drawText(bbox.adjusted(0, space, 0, 0),
                          Qt.AlignHCenter | Qt.AlignTop, TEXT_BOOKLET_SUMMARY)
    self.painter.setFont(self.font)

    # two columns below the title
    rect = bbox.adjusted(space, space + metrics.height(), 0, 0)
    flags = Qt.AlignLeft | Qt.AlignVCenter
    self.painter.drawText(rect, flags, labels)
    rect.setLeft(rect.left() + space
                 + metrics.boundingRect(rect, flags, labels).width())
    self.painter.drawText(rect, flags, values)
    self.paintFrame(bbox)

  def paintFooter(self):
    # the text document makes the link clickable
    self.painter.save()
    self.painter.translate(self.footerPos)
    self.footer.drawContents(self.painter)
    self.painter.restore()

  def paintFrame(self, bbox):
    pen = QPen(QColor(0,0,0),3)
    self.painter.setPen(pen)
    self.painter.setBrush(QColor(Qt.transparent))
    self.painter.drawRect(bbox)
