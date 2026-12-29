# -*- coding: utf-8 -*-
"""
 HikeCraft
 author: georand
 date: 2026
"""

import math

from PySide6.QtCore import (Qt, Signal, QThread, Slot, QPoint, QRect, QLine, )
from PySide6.QtGui import (QPdfWriter, QPageSize, QPageLayout,
                           QPainter, QColor, QPalette, QBrush, QPen, QFont,
                           QFontMetrics, QPolygon, QPixmap, QCursor)
from PySide6.QtWidgets import ( QApplication, QDialog, QDialogButtonBox,
                                QProgressBar, QVBoxLayout)

from utils import common
from settings import *
from utils.download import Cache
from geo.profile import Profile, computeTextSize, triangle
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
    buttonBox.rejected.connect(self.cancelCompute)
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
    self.booklet.start()
    return super().exec()

  def cancelCompute(self):
    self.booklet.stop()
    QApplication.restoreOverrideCursor()

  @Slot(str)
  def accept(self):
    super().accept()
    QApplication.restoreOverrideCursor()

  @Slot(str)
  def updateProgress(self, value):
    self.progressBar.setValue(value)

class Booklet(QThread):
  finished = Signal()
  progress = Signal(float)
  def __init__(self, mapTiles, demTiles, tracks):
    super().__init__()

    self.mapTiles = mapTiles
    self.mapTiles.tileReceived.connect(self.onNewMapTile)
    self.demTiles = demTiles
    self.demTiles.tileReceived.connect(self.onNewDemTile)
    self.tracks = tracks

    self.tilesToBeDownloaded = []
    self.selectedTrackIds = None
    self.abort = False

    self.font = QFont()
    self.font.setPointSize(11)
    self.painter = None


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
      self.abort = False

    self.pdfWriter = QPdfWriter(filename)
    self.pdfWriter.setPageSize(pageSizeId)
    self.pdfWriter.setResolution(pageDefinition)
    self.pdfWriter.setPageOrientation(QPageLayout.Portrait)
    self.painter = QPainter(self.pdfWriter)
    self.painter.setFont(self.font)
    self.painter.setRenderHint(QPainter.TextAntialiasing)

    #compute the dimension of each element in the page

    # better than paint.viewport() in case of orientation change
    paintRect = self.pdfWriter.pageLayout().paintRectPixels(
      self.pdfWriter.resolution())
    paintRect.moveTo(0,0)

    self.spacer = paintRect.width() * 0.02
    titleHeight = paintRect.height() * 1/30
    mapHeight = paintRect.height() * 4/5
    profileWidth = paintRect.width() * 3/4

    self.rectTitle = QRect(0,0, paintRect.width(), titleHeight)
    self.rectMap = QRect(0, titleHeight+self.spacer, paintRect.width(), mapHeight)
    self.rectProfile = QRect(paintRect.width()-profileWidth,
                             mapHeight+titleHeight+2*self.spacer,
                             profileWidth,
                             paintRect.height()-mapHeight-titleHeight-2*self.spacer)
    self.rectSummary = QRect(0,
                             mapHeight+titleHeight+2*self.spacer,
                             paintRect.width()-profileWidth-self.spacer,
                             paintRect.height()-mapHeight-titleHeight-2*self.spacer)


    # compute the number of tiles to download

    tileDim = self.mapTiles.getTileResolution()

    self.totalPages = len(self.selectedTrackIds)
    self.pageNum = 0
    self.nbMapTilesToDownload = 0
    self.nbDownloadedTiles = 0

  def stop(self):
    self.abort = True
    self.finished.emit()
    self.wait()

  def run(self):
    for self.pageNum, trackId in enumerate(self.selectedTrackIds):

      if self.pageNum:
        self.pdfWriter.newPage()
      # if page is upside down (Qt bug?)
      # # Move origin to bottom-right
      # self.painter.translate(paintRect.width(), paintRect.height())
      # # Flip both horizontally and vertically
      # self.painter.scale(-1, -1)

      data = self.tracks.getTrackMetrics(trackId)
      markers = self.tracks.getMarkers(trackId)

      self.downloadMapTiles(data, self.rectMap)
      if self.abort:
        return
      self.downloadDemTiles(data)
      if self.abort:
        return

      self.paintTitle(data, self.rectTitle)

      profile = Profile(markers, data, self.rectProfile.width() -self.spacer,
                        self.rectProfile.height(), self.font)
      self.paintProfile(data, profile, self.rectProfile)

      self.paintMap(markers, profile.curve['distMarkers'], self.rectMap)

      self.paintSummary(data, self.rectSummary)

      progress = self.pageNum / self.totalPages * 100
      self.progress.emit(progress)

      if self.abort:
        return

    self.painter.end()
    self.finished.emit()

  def downloadMapTiles(self, data, bbox):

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

    # map tiles
    self.tilesToBeDownloaded = []
    for x in range(self.TLTile[0], self.BRTile[0]):
      for y in range (self.TLTile[1], self.BRTile[1]):
        tileID = (x, y, self.zoom)
        self.tilesToBeDownloaded.append(tileID)
        self.mapTiles.downloadTile(tileID)

    while self.tilesToBeDownloaded:
      self.sleep(1)
      if self.abort:
        return

  def downloadDemTiles(self, data):
    latLon0 = [round(data['maxLat']), round(data['minLon'])]
    latLon1 = [int(data['minLat']), int(data['maxLon'])]

    self.tilesToBeDownloaded = []
    for x in range(latLon1[0], latLon0[0]):
      for y in range(latLon1[1], latLon0[1]):
        tileID = (x,y)
        self.tilesToBeDownloaded.append(tileID)
        self.demTiles.downloadTile(tileID)

    while self.tilesToBeDownloaded:
      self.sleep(1)
      if self.abort:
        return

  def onNewMapTile(self, tileID, errorStatus):
    self.onNewTile(self.mapTiles, tileID, errorStatus)

  def onNewDemTile(self, tileID, errorStatus):
    self.onNewTile(self.demTiles, tileID, errorStatus)

  def onNewTile(self, tiles, tileID, errorStatus):
    if tileID not in self.tilesToBeDownloaded:
      return
    if errorStatus == 499: # download aborted
      tiles.downloadTile(tileID)
    elif errorStatus is None or not tiles.failures.willRetry(tileID):
      # tile received, or skipped after a definitive failure
      self.tilesToBeDownloaded.remove(tileID)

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
        tilePM = self.mapTiles.getPixmap((x, y, self.zoom))
        if tilePM:
          pixPainter.drawPixmap((x - self.TLTile[0]) * tileDim,
                                (y - self.TLTile[1])*tileDim, tilePM)

    # draw the track
    TLLL = getLatLonFromMapTileId(self.TLTile)
    BRLL = getLatLonFromMapTileId(self.BRTile)
    pixPainter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    for i, m in enumerate(markers):
      x = int( (m.latLon[1] - TLLL[1]) / (BRLL[1] - TLLL[1])
              * pixmap.width())
      y = int( (m.latLon[0] - TLLL[0]) / (BRLL[0] - TLLL[0])
              * pixmap.height())
      if i :
        pen = QPen(QColor(0,0,255), 3)
        pixPainter.setPen(pen)
        pixPainter.drawLine(x0, y0, x, y)
      else:
        # start triangle
        pixPainter.setPen(Qt.transparent)
        pixPainter.setBrush(QColor(0, 0, 255))
        pixPainter.drawPolygon(triangle(x, y, 20))
      x0, y0 = x, y
    # finnish square
    pixPainter.setPen(Qt.transparent)
    pixPainter.setBrush(QColor(0, 0, 255))
    s = 20
    pixPainter.drawRect(x-s/2, y-s/2, s, s)

    # draw the distance markers
    for m in distMarkers:
      x = int( (m['lon'] - TLLL[1]) / (BRLL[1] - TLLL[1])
              * pixmap.width())
      y = int( (m['lat'] - TLLL[0]) / (BRLL[0] - TLLL[0])
              * pixmap.height())
      pixPainter.setPen(Qt.transparent)
      pixPainter.setBrush(QColor(0, 0, 255))
      s = 12
      pixPainter.drawEllipse(x-s/2, y-s/2, s, s)
    pixPainter.end()

    # crop the pixmap to fit the paint rectangle
    delta = [int(abs(bbox.width()  - pixmap.rect().width())),
             int(abs(bbox.height() - pixmap.rect().height()))]
    pixmapRect =  QRect(delta[0]/2, delta[1]/2,
                         pixmap.rect().width()  - 1*delta[0],
                         pixmap.rect().height() - 1*delta[1])
    self.painter.drawPixmap(QPoint(bbox.x(),bbox.y()),pixmap, pixmapRect)
    self.paintAttribution(bbox)
    self.paintFrame(bbox)

  def paintAttribution(self, bbox):
    # map source credits in the bottom left corner
    text = self.mapTiles.getAttribution()
    font = QFont()
    font.setPointSize(7)
    self.painter.setFont(font)
    rect = self.painter.fontMetrics().boundingRect(text)
    rect = QRect(0, 0, rect.width() + 12, rect.height() + 6)
    rect.moveBottomLeft(QPoint(bbox.left() + 2, bbox.bottom() - 2))
    self.painter.fillRect(rect, QColor(255, 255, 255, 180))
    self.painter.setPen(QColor(0, 0, 0))
    self.painter.drawText(rect, Qt.AlignCenter, text)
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

    s = " Total Distance: {}\n Total Time:        {}\n Total Ascent:    {}\n Total Descent: \t{}".format(sDist, sTime, sAscent, sDescent)

    w, h = computeTextSize(self.font, s)
#    bbox.moveTop(bbox.top() + (bbox.height() - 4*h)/2)
    rect= QRect(bbox.x(), bbox.top() + (bbox.height() - 4*h)/2,
                 bbox.width(), bbox.height())
    self.painter.setPen(QPen(QColor(PROFILE_COLORS[1]), 1))
    self.painter.drawText(rect, s)
    self.paintFrame(bbox)

  def paintFrame(self, bbox):
    pen = QPen(QColor(0,0,0),3)
    self.painter.setPen(pen)
    self.painter.setBrush(QColor(Qt.transparent))
    self.painter.drawRect(bbox)
