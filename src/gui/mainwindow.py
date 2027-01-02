# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from html import escape as html_escape
from pathlib import Path

from PySide6.QtWidgets import (QApplication, QMainWindow, QMenuBar, QMenu,
                               QFileDialog,
                               QWidget,     QSplitter,
                               QVBoxLayout, QLabel,
                               )
from PySide6.QtGui import (QAction, QKeySequence, QIcon, QCursor,
                           QPainter, QPen,
                           )
from PySide6.QtCore import (Qt, QEvent, Slot, Signal, QCoreApplication,
                            QTimer, QDir, QSize, QPoint, QRect,
                            )

from PySide6.QtWebEngineWidgets import QWebEngineView

from utils import common
from utils.download import getNbDownloads
from settings import *
from gui.dialogs import *
from gui.mapview import MapView
from gui.profileview import ProfileView
from gui.treeview import TreeView
from geo.maptiles import MapTiles
from geo.demtiles import DemTiles
from geo.demsources import getDemSource
from geo.tracks import Tracks
from export.booklet import BookletDialog

class MainWindow(QMainWindow):
  finalizeInitialization = Signal()
  itemSelect = Signal(object)
  markerMoved = Signal(object)
  markerChanged = Signal(object)
  markerInsert = Signal(object)
  markerRemove = Signal(object)
  trackCreate = Signal(object)
  trackSave = Signal(object)
  trackDelete = Signal(object)
  trackExtend = Signal(object, object)
  trackRename = Signal(object, object)
  trackSelected = Signal(object)
  trackExportToPDF = Signal(object)
  trackReorder = Signal(object)
  trackInvert = Signal(object)
  trackSplit= Signal(object)
  trackJoin= Signal(object, object)
  flatSpeedChanged = Signal(float)

  def __init__(self, filePath, parent=None):
    """
    filePath: file given as argument
    """
    super().__init__(parent)
    self.argumentFile = filePath

    self.tracks = Tracks()
    self.currentMarker = None
    self.openedFile = None
    self.previousDir = None
    self.changeMade = False
    self.severalFiles = False # True if the list mixes several opened files
    self.treeWidthLocked = False # True if the user has moved the separator
    self.finalizeInitialization.connect(self.onFinalizeInitialization)

    self.mapTiles = MapTiles()
    self.demTiles = DemTiles()
    self.demTiles.tileReceived.connect(self.onNewDemTile)

  ########################################################################
  #                              Actions
  ########################################################################

  def eventFilter(self, obj, event):
    if ( obj is self.hSplitter.handle(1)
         and event.type() == QEvent.MouseButtonDblClick ):
      # double click on the separator: back to the automatic width
      self.treeWidthLocked = False
      self.updateTreeWidth(shrink=True)
      return True
    return super().eventFilter(obj, event)

  @Slot()
  def onTreeSeparatorMoved(self):
    # keep the width chosen by the user
    self.treeWidthLocked = True

  def updateTreeWidth(self, shrink=False):
    """
    Adjust the width of the track list to its labels, up to TREE_MAX_WIDTH
    shrink: if False, the width can only increase, to avoid moving the map
            at each modification
    """
    if self.treeWidthLocked or self.treeView.isHidden():
      return
    size = min(self.treeView.getBestWidgetWidth(),
               int(self.width() * TREE_MAX_WIDTH))
    if shrink or size > self.hSplitter.sizes()[0]:
      self.hSplitter.setSizes([size, self.hSplitter.size().width() - size])

  def resizeEvent(self, event):
    super().resizeEvent(event)

    # Resize the splitter to maximize the map space
    self.updateTreeWidth(shrink=True)
    size = 0
    for w in self.vSplitter.widget(1).findChildren(QWidget):
      size = max(size, w.minimumSizeHint().height())
    self.vSplitter.setSizes([self.vSplitter.size().height() - size, size])
#    self.profileView.update()

  @Slot(object)
  def OnUpdateStatusBarLatLonZoom(self, zoom, latLon):
    self.statusLatLon.setText(TEXT_STATUS_LATLON.format(*latLon))
    viewport = self.mapView.viewport()
    if ( self.mapView.scene().isSmallerThanDemTile()
         and viewport.rect().contains(viewport.mapFromGlobal(QCursor.pos())) ):
      # download the tile under the mouse if needed
      ele = self.demTiles.getElevation(latLon)
    else:
      # too many tiles to download
      ele = self.demTiles.getLoadedElevation(latLon)
    self.statusEle.setText(TEXT_STATUS_ELEVATION.format(ele)
                           if ele != MIN_ELEVATION
                           else TEXT_STATUS_NO_ELEVATION)
    self.statusZoom.setText(TEXT_STATUS_ZOOM.format(zoom))

  def getStatusMessage(self):
    '''
    message about the downloads, the first one that applies
    return (text, isError, needLogin)
    '''
    nbElevations = getNbDownloads(self.demTiles.tiles)
    nbMaps = getNbDownloads(self.mapTiles.tiles)
    wasDownloading = self.isDownloading
    self.isDownloading = nbElevations + nbMaps > 0
    # ignore the short downloads and the tiles read from the cache
    if self.isDownloading and wasDownloading:
      texts = []
      if nbElevations:
        texts.append(TEXT_STATUS_DOWNLOADING_ELEVATIONS.format(nbElevations))
      if nbMaps:
        texts.append(TEXT_STATUS_DOWNLOADING_MAPS.format(nbMaps))
      return TEXT_STATUS_DOWNLOADING.format(', '.join(texts)), False, False

    # only the tiles that are needed now
    demTileIDs = self.tracks.getMissingDemTiles()
    if demTileIDs and getDemSource().needsAuth:
      if self.demTiles.getAuth()[0] is None:
        return TEXT_STATUS_NO_LOGIN, True, True
      if self.demTiles.authFailed:
        return TEXT_STATUS_BAD_LOGIN, True, True
    demErrors = self.demTiles.failures.getErrors(demTileIDs)
    errors = demErrors | self.mapTiles.failures.getErrors(
      self.mapView.scene().visibleTileRect)
    if 408 in errors:
      return TEXT_STATUS_UNREACHABLE, True, False
    if demErrors & {403, 404}:
      return TEXT_STATUS_NO_DATA, True, False
    if errors:
      return TEXT_STATUS_MISSING, True, False
    return '', False, False

  @Slot()
  def updateStatusMessage(self):
    text, isError, needLogin = self.getStatusMessage()
    if text != self.statusMessage.text():
      self.statusMessage.setText(text)
      self.statusMessage.setStyleSheet(
        f"color: {STATUS_ERROR_COLOR};" if isError else "")
      self.statusMessage.setClickable(needLogin)
    self.statusMapSource.setText(TEXT_STATUS_MAP_SOURCE.format(
      MAP_SOURCES[self.getConfigValue('mapSource')]['name']))
    self.statusDemSource.setText(TEXT_STATUS_DEM_SOURCE.format(
      DEM_SOURCES[self.getConfigValue('demSource')]['label']))

  @Slot()
  def onActionNew(self):
    if self.changeMade and self.tracks.getTrackIds():
      dlg = BaseDialog(TEXT_UNSAVE, ["Cancel", "Don\'t Save", "Save"],
                       default=2, parent=self)
      if dlg.exec() != QDialog.Accepted:
        return
      if dlg.selectedButton == 2: # Save
        self.saveTracks(self.openedFile)
        if self.changeMade: # save canceled or failed -> keep the tracks
          return
    for key in self.tracks.getTrackIds()[:]:
      self.onTrackDelete(key, False)
    self.setOpenedFile(None)
    self.changeMade = False # nothing left to save
    self.updateTreeWidth(shrink=True)

  @Slot()
  def onActionOpen(self):
    path = self.previousDir if self.previousDir else Path('.')
    rsl = QFileDialog.getOpenFileName(self, "Open track file",
                                      str(path.resolve()),
                                      "GPX Files (*.gpx)")
    if rsl[0]:
      self.loadFile(rsl[0])

  @Slot()
  def onActionSave(self):
      self.saveTracks(self.openedFile)

  @Slot()
  def onActionSaveAs(self):
    self.saveTracks()

  @Slot()
  def onActionExportPDF(self):
    self.exportTracksToPDF()

  @Slot()
  def onActionQuit(self):
    self.close()

  @Slot()
  def onActionCopyPosition(self):
    latLon = self.getCenterLatLon()
    QApplication.clipboard().setText(f"{latLon[0]:.6f}, {latLon[1]:.6f}")

  @Slot()
  def onActionSettings(self):
    self.editSettings()

  @Slot()
  def onActionGoto(self):
    dlg = GotoDialog(parent=self)
    if dlg.exec():
      lat, lon= dlg.getLalon()
      if lat and lon:
        self.mapView.scene().goto([lat,lon])

  @Slot()
  def onActionZoomIn(self):
    self.mapView.changeZoom(1, useMousePos=False)

  @Slot()
  def onActionZoomOut(self):
    self.mapView.changeZoom(-1, useMousePos=False)

  @Slot()
  def onActionShowProfileView(self, checked):
    if checked:
      self.profileView.show()
    else:
      self.profileView.hide()

  @Slot()
  def onActionShowTreeView(self, checked):
    if checked:
      self.treeView.show()
      self.updateTreeWidth(shrink=True)
    else:
      self.treeView.hide()

  @Slot()
  def onHelp(self):
    file  = common.appDir / RESOURCE_DIR / HELP_FILE
    try:
      file.open('rb').close()
    except OSError: # missing or unreadable file
      MessageBoxWithOk(TEXT_NO_HELP, parent=self).exec()
      return
    self.webView.load(file.as_uri())
    self.webView.setWindowTitle("Help")
    screen = QApplication.primaryScreen()
    rect = screen.availableGeometry()
    self.webView.resize(rect.width()/2, rect.height())
    self.webView.show()

  @Slot()
  def onAbout(self):
    dlg = MessageBoxWithOk(TEXT_ABOUT, parent=self)
    dlg.exec()

  @Slot()
  def closeEvent(self, event):
    # ask to save
    if self.changeMade and self.getConfigValue('askSaveOnExit'):
      dlg = SaveOnQuit(TEXT_UNSAVE, ["cancel", "Don\'t Save", "Save"],
                       default=2, parent=self)
      rsl = dlg.exec()
      if rsl == QDialog.Accepted:
        if dlg.selectedButton == 2: #Save
          self.saveTracks(self.openedFile)
      else:
        event.ignore()
        return

    # save some config values
    if self.openedFile is not None:
      common.config.setValue('recentFile', self.openedFile)
    else:
      common.config.setValue('recentFile', '')
    common.config.setValue('recentTrack', self.getSelectedPosition())

    common.config.setValue('geometry',
      [ self.geometry().x(), self.geometry().y(),
        self.geometry().width(), self.geometry().height() ])

    common.config.setValue('mapSize',[self.mapView.width(),
                                    self.mapView.height()])

    if self.getConfigValue('memorizePosition'):
      common.config.setValue('zoom', self.mapView.mapScene.zoom)
      center = self.getCenterLatLon()
      common.config.setValue('center', [round(center[0], 5),
                                      round(center[1], 5)])
    common.config.saveConfig()

    # stop downloads
    # (flush the map tiles, otherwise the aborted ones would be requested again)
    self.mapTiles.flushTiles(True)
    self.demTiles.stopDownloads(waitForFinish=True)

  def keyPressEvent(self, event):
    key = event.key()
    if key == Qt.Key_Escape:
      pass
    if key == Qt.Key_F5: # reload the missing tiles and redraw the map scene
      self.mapTiles.failures.clear()
      self.demTiles.failures.clear()
      self.tracks.requestMissingElevations()
      self.mapView.scene().getSceneTiles()
      self.mapView.scene().update()
    elif event.key() == Qt.Key_Tab and event.modifiers() == Qt.ControlModifier:
      self.selectNextTrack()
    else:
      super().keyPressEvent(event)

  @Slot()
  def onFinalizeInitialization(self):
    # load the file passed through argument, or else the last opened file
    recentTrack = ''
    if self.argumentFile is not None:
      filePath = self.argumentFile
    elif common.config.getValue('openLastFileOnStart'):
      # not getValue(), which would split a path containing a comma
      filePath = common.config.get('LocalStorage', 'recentFile')
      if filePath:
        # relative to appDir for the example, absolute for the other files
        filePath = common.appDir / filePath
        if not filePath.is_file():
          filePath = None # missing file: start with the map only
        recentTrack = common.config.get('LocalStorage', 'recentTrack')
    else:
      filePath = None
    if filePath and not self.loadFile(filePath):
      # discard the argument and start with the map only
      text = TEXT_BAD_FILE.format(html_escape(str(filePath)))
      MessageBoxWithOk(text, parent=self).exec()
    elif recentTrack == '0': # nothing was selected
      self.onSelectItem(None)
    elif recentTrack.isdecimal():
      # select the first marker of the track and focus the map on the track
      trackIDs = self.treeView.getItemValueList()
      if 0 < int(recentTrack) <= len(trackIDs):
        marker = self.tracks.getMarkers(trackIDs[int(recentTrack) - 1])[0]
        self.onSelectItem(marker)
        if self.tracks.isPoint(marker.trackID):
          # nothing to fit: center the map and keep the zoom
          self.mapView.scene().goto(marker.latLon)
        else:
          # False: adapt the zoom and the position to this track only
          self.mapView.displayTrack(marker.trackID, False)

    # set the DEM credentials
    demSource = DEM_SOURCES[self.getConfigValue('demSource')]
    if ( demSource['registerUrl']
         and not self.getConfigValue('earthdataAuth') ):
      self.editSettings('Elevation')

    self.update()
    for child in self.findChildren(QWidget):
        child.update()

  @Slot()
  def onNewDemTile(self, tileID, errorStatus):
    if errorStatus is None:
      self.tracks.updateElevationWithNewDemTile(tileID)
      self.mapView.updateStatusBar()
      if self.currentMarker:
        self.profileView.updateProfile(self.currentMarker)
    elif errorStatus == 499: # download aborted
      self.demTiles.downloadTile(tileID)
    # the other errors are handled by demTiles

  @Slot()
  def onSelectItem(self, item):
    marker = self.tracks.getNearbyMarker(item)
    if marker :
      if self.currentMarker and marker.trackID != self.currentMarker.trackID:
        self.tracks.selectTrack(self.currentMarker.trackID, False)
      if ( not self.currentMarker
           or marker.trackID != self.currentMarker.trackID ):
        self.tracks.selectTrack(marker.trackID, True)
      self.treeView.selectItem(marker.trackID, False)
      self.profileView.updateProfile(marker)
      self.mapView.displayTrackMarker(marker)
      if self.currentMarker:
        self.currentMarker.select(False)
        self.currentMarker.setZValue(10)
      marker.select(True)
      marker.setZValue(20)
      self.currentMarker = marker
    elif not marker:
      if self.currentMarker:
        if self.currentMarker.trackID in self.tracks.getTrackIds():
          self.tracks.selectTrack(self.currentMarker.trackID, False)
        self.currentMarker.setZValue(10)
        self.treeView.unselectItems()
        self.profileView.updateProfile(None)
      self.currentMarker = None

  @Slot()
  def onMarkerMoved(self, marker):
    self.tracks.updateLines(marker)

  @Slot()
  def onMarkerChanged(self, marker):
    self.changeMade = True
    self.tracks.updateGeoData(marker)
    self.profileView.updateProfile(marker)

  @Slot()
  def onMarkerRemove(self, marker):
    self.changeMade = True
    trackID = marker.trackID
    selectMarker = self.tracks.removeMarker(marker)
    if ( not self.currentMarker
         or self.currentMarker.trackID != trackID ):
      return
    if selectMarker:
      if self.tracks.getNbTrackPoints(trackID) == 1:
        # if track is now a point, move it to the point group in tree view
        self.treeView.changeParent(trackID)
      self.profileView.updateProfile(selectMarker)
      self.onSelectItem(selectMarker)
    else:
      self.treeView.removeItem(trackID)
      self.onSelectItem(None)

  @Slot()
  def onMarkerInsert(self, item):
    if not self.tracks.isPoint(item.trackID):
      self.changeMade = True
      selectMarker = self.tracks.insertMarker(item)
      self.onSelectItem(selectMarker)

  @Slot()
  def onTrackCreate(self, marker):
    self.changeMade = True
    trackID = self.tracks.createTrack(marker)
    trackName = self.tracks.getName(trackID)
    self.treeView.appendItem(trackID)
    self.onSelectItem(marker)

  @Slot()
  def onTrackExtend(self, marker, newPos):
    self.changeMade = True
    wasPoint = self.tracks.isPoint(marker.trackID)
    selectMarker = self.tracks.extendTrack(marker, newPos)
    if wasPoint:
      self.treeView.changeParent(marker.trackID)
    # else:
    #   self.onSelectItem(selectMarker)
    self.onSelectItem(selectMarker)

  @Slot()
  def onTrackSave(self, trackID):
    self.saveTracks(None, trackID)

  @Slot()
  def onTrackExportToPDF(self, trackID):
    self.exportTracksToPDF(None, trackID)

  @Slot()
  def onTrackDelete(self, trackID, confirm=True):
    dlg = MessageBox(TEXT_DELETE_TRACK, parent=self)
    if not confirm or dlg.exec():
      self.changeMade = True
      self.onSelectItem(None)
      if isinstance(trackID, list):
        trackList = trackID
      else:
        trackList = [trackID]
      for tID in trackList:
        self.treeView.removeItem(tID)
        self.tracks.deleteTrack(tID)

  @Slot()
  def onTrackRename(self, trackID, name):
    if name != self.tracks.getName(trackID):
      self.changeMade = True
      self.tracks.renameTrack(trackID, name)
      self.treeView.renameItem(trackID, name)

  @Slot()
  def onTrackSelected(self, trackID):
    if self.currentMarker and self.currentMarker.trackID == trackID:
      return
    if trackID:
      marker = self.tracks.getMarkers(trackID)[-1]
      self.onSelectItem(marker)
    else:
      self.onSelectItem(None)

  @Slot()
  def onTrackReorder(self, trackIDList):
    # points and tracks are saved separately: compare their order separately
    order = sorted(self.tracks.getTrackIds(), key=self.tracks.isPoint)
    newOrder = sorted(trackIDList, key=self.tracks.isPoint)
    if newOrder != order:
      self.changeMade = True
    self.tracks.reorderTracks(trackIDList)

  @Slot()
  def onTrackInvert(self, trackID):
    if not self.tracks.isPoint(trackID):
      self.changeMade = True
    marker = self.tracks.invert(trackID)
    if marker:
      self.currentMarker = None
      self.onSelectItem(marker)

  @Slot()
  def onTrackSplit(self, item):
    marker = self.tracks.getNearbyMarker(item)
    marker1, marker2 = self.tracks.splitTrack(marker)
    if not marker2: # the track is too short to be split
      return
    self.changeMade = True
    self.treeView.appendItem(marker2.trackID)
    self.tracks.reorderTracks(self.treeView.getItemValueList())
    self.onSelectItem(marker2)

  @Slot()
  def onTrackJoin(self, marker1, marker2):
    dlg = MessageBox(TEXT_JOIN_TRACK, parent=self)
    if dlg.exec():
      self.changeMade = True
      wasPoint = self.tracks.getNbTrackPoints(marker1.trackID) == 1
      selectMarker = self.tracks.joinTracks(marker1, marker2)
      self.treeView.removeItem(marker2.trackID)
      if wasPoint:
        self.treeView.changeParent(marker1.trackID)
      self.tracks.reorderTracks(self.treeView.getItemValueList())
      self.onSelectItem(selectMarker)

  @Slot(float)
  def onFlatSpeedChanged(self, speed):
    common.config.setValue('flatSpeed', round(speed, 1))
    self.tracks.updateHikingTimes()
    self.profileView.updateProfile(self.currentMarker)

  ########################################################################
  #                            GUI SETUP
  ########################################################################

  def initialize(self):

    self.setWindowTitle(APP_NAME)

    # position and resize the window app as the last time
    g = self.getConfigValue('geometry')
    r = QRect(int(g[0]), int(g[1]), int(g[2]), int(g[3]))
    self.setGeometry(r)

    self.profileView = ProfileView(parent = self)
    self.treeView = TreeView(parent = self)
    self.mapView = MapView(parent = self)
    self.webView = QWebEngineView()

    self.hSplitter = QSplitter(Qt.Horizontal)
    self.hSplitter.addWidget(self.treeView)
    self.hSplitter.addWidget(self.mapView)
    # only the map follows the size of the window
    self.hSplitter.setStretchFactor(0, 0)
    self.hSplitter.setStretchFactor(1, 1)
    self.hSplitter.splitterMoved.connect(self.onTreeSeparatorMoved)
    self.hSplitter.handle(1).installEventFilter(self)
    # adjust once, after all the changes in progress
    self.treeWidthTimer = QTimer(self, singleShot=True, interval=0)
    self.treeWidthTimer.timeout.connect(self.updateTreeWidth)
    self.treeView.model().rowsInserted.connect(
      lambda *args: self.treeWidthTimer.start())
    self.treeView.model().itemChanged.connect(
      lambda *args: self.treeWidthTimer.start())

    # create the central Widget
    self.vSplitter = QSplitter(Qt.Vertical)
    self.vSplitter.addWidget(self.hSplitter)
    self.vSplitter.addWidget(self.profileView)
    self.setCentralWidget(self.vSplitter)

    # resize the widgets
    mapSize = self.getConfigValue('mapSize')
    self.hSplitter.setSizes([self.hSplitter.size().width() - mapSize[0],
                             mapSize[0]])
    self.vSplitter.setSizes([mapSize[1],
                             self.vSplitter.size().height() - mapSize[1]])

    # status bar
    self.mapView.updateStatusBarLatLonZoom.connect(
      self.OnUpdateStatusBarLatLonZoom)
    # the map can move under the mouse
    self.mapView.scene().sceneRectChanged.connect(
      lambda: self.mapView.updateStatusBar())
    self.statusBar().setLayoutDirection(Qt.LeftToRight)
    self.statusLatLon = QLabel()
    self.statusLatLon.setToolTip(TEXT_STATUS_LATLON_TIP)
    self.statusEle = QLabel()
    self.statusEle.setToolTip(TEXT_STATUS_ELEVATION_TIP)
    self.statusZoom = QLabel()
    self.statusZoom.setToolTip(TEXT_STATUS_ZOOM_TIP)
    for label, longestText in (
        (self.statusLatLon, TEXT_STATUS_LATLON.format(-88.88888, -188.88888)),
        (self.statusEle, TEXT_STATUS_ELEVATION.format(8888)),
        (self.statusZoom, TEXT_STATUS_ZOOM.format(88)) ):
      # constant width, to avoid moving the next labels
      label.setMinimumWidth(
        label.fontMetrics().horizontalAdvance(longestText) + 10)
      self.statusBar().addWidget(label)
    self.statusMessage = ClickableLabel()
    self.statusMessage.setClickable(False)
    self.statusMapSource = ClickableLabel()
    self.statusMapSource.setToolTip(TEXT_STATUS_MAP_SOURCE_TIP)
    self.statusDemSource = ClickableLabel()
    self.statusDemSource.setToolTip(TEXT_STATUS_DEM_SOURCE_TIP)
    for label, page in ( (self.statusMessage, 'Elevation'),
                         (self.statusMapSource, 'Map'),
                         (self.statusDemSource, 'Elevation') ):
      label.setContentsMargins(10, 0, 10, 0)
      label.clicked.connect(lambda page=page: self.editSettings(page))
      self.statusBar().addPermanentWidget(label)
    self.isDownloading = False
    self.updateStatusMessage()
    # the tiles change of state in many places: check them regularly
    self.statusTimer = QTimer(self)
    self.statusTimer.timeout.connect(self.updateStatusMessage)
    self.statusTimer.start(STATUS_REFRESH)

    # connect signals
    self.itemSelect.connect(self.onSelectItem)
    self.markerMoved.connect(self.onMarkerMoved)
    self.markerChanged.connect(self.onMarkerChanged)
    self.markerRemove.connect(self.onMarkerRemove)
    self.markerInsert.connect(self.onMarkerInsert)
    self.trackCreate.connect(self.onTrackCreate)
    self.trackSave.connect(self.onTrackSave)
    self.trackDelete.connect(self.onTrackDelete)
    self.trackExtend.connect(self.onTrackExtend)
    self.trackRename.connect(self.onTrackRename)
    self.trackSelected.connect(self.onTrackSelected)
    self.trackExportToPDF.connect(self.onTrackExportToPDF)
    self.trackReorder.connect(self.onTrackReorder)
    self.trackInvert.connect(self.onTrackInvert)
    self.trackSplit.connect(self.onTrackSplit)
    self.trackJoin.connect(self.onTrackJoin)
    self.flatSpeedChanged.connect(self.onFlatSpeedChanged)

    # actions
    self.actionNew = QAction('&New', self)
    self.actionNew.setShortcut(QKeySequence("Ctrl+N"))
    self.actionNew.triggered.connect(self.onActionNew)
    self.actionOpen = QAction('&Open...', self)
    self.actionOpen.setShortcut(QKeySequence("Ctrl+O"))
    self.actionOpen.triggered.connect(self.onActionOpen)
    self.actionSave = QAction('&Save', self)
    self.actionSave.setShortcut(QKeySequence("Ctrl+S"))
    self.actionSave.triggered.connect(self.onActionSave)
    self.actionSaveAs = QAction('Save &As', self)
    self.actionSaveAs.setShortcut(QKeySequence("Ctrl+Shift+S"))
    self.actionSaveAs.triggered.connect(self.onActionSaveAs)
    self.actionExportPDF = QAction('&Export as PDF Booklet', self)
    self.actionExportPDF.setShortcut(QKeySequence("Ctrl+E"))
    self.actionExportPDF.triggered.connect(self.onActionExportPDF)
    self.actionQuit = QAction('&Quit', self)
    self.actionQuit.setShortcut(QKeySequence("Ctrl+Q"))
    self.actionQuit.triggered.connect(self.onActionQuit)
    self.actionCopyPosition = QAction('&Copy Coordinate', self)
    self.actionCopyPosition.setShortcut(QKeySequence("Ctrl+C"))
    self.actionCopyPosition.triggered.connect(self.onActionCopyPosition)
    self.actionSettings = QAction('&Settings', self)
    self.actionSettings.setShortcut(QKeySequence("Ctrl+T"))
    self.actionSettings.triggered.connect(self.onActionSettings)
    self.actionGoto = QAction('&Goto...', self)
    self.actionGoto.setShortcut(QKeySequence("Ctrl+G"))
    self.actionGoto.triggered.connect(self.onActionGoto)
    self.actionZoomIn = QAction('Zoom &In', self)
    self.actionZoomIn.setShortcut(QKeySequence("+"))
    self.actionZoomIn.triggered.connect(self.onActionZoomIn)
    self.actionZoomOut = QAction('Zoom &Out', self)
    self.actionZoomOut.setShortcut(QKeySequence("-"))
    self.actionZoomOut.triggered.connect(self.onActionZoomOut)
    self.actionShowProfileView = QAction('Show &Profile View',
                                         self, checkable=True)
    self.actionShowProfileView.triggered.connect(self.onActionShowProfileView)
    self.actionShowTreeView = QAction('Show &List View',
                                      self, checkable=True)
    self.actionShowTreeView.triggered.connect(self.onActionShowTreeView)
    self.actionHelp = QAction('&Help', self)
    self.actionHelp.setShortcut(QKeySequence("F1"))
    self.actionHelp.triggered.connect(self.onHelp)
    self.actionAbout = QAction('&About', self)
    self.actionAbout.triggered.connect(self.onAbout)

    # menu
    self.menuBar = self.menuBar()
    self.menuBar.setGeometry(QRect(0, 0, 400, 27))
    self.menuFile = QMenu('&File',self.menuBar)
    self.menuFile.addAction(self.actionNew)
    self.menuFile.addSeparator()
    self.menuFile.addAction(self.actionOpen)
    self.menuFile.addAction(self.actionSave)
    self.menuFile.addAction(self.actionSaveAs)
    self.menuFile.addAction(self.actionExportPDF)
    self.menuFile.addSeparator()
    self.menuFile.addAction(self.actionQuit)
    self.menuBar.addAction(self.menuFile.menuAction())
    self.menuEdit = QMenu('&Edit',self.menuBar)
    self.menuEdit.addAction(self.actionCopyPosition)
    self.menuEdit.addAction(self.actionSettings)
    self.menuBar.addAction(self.menuEdit.menuAction())

    self.menuView = QMenu('&View',self.menuBar)
    self.menuView.addAction(self.actionGoto)
    self.menuView.addSeparator()
    self.menuView.addAction(self.actionZoomIn)
    self.menuView.addAction(self.actionZoomOut)
    self.menuView.addSeparator()
    self.menuView.addAction(self.actionShowProfileView)
    self.actionShowProfileView.setChecked(True)
    self.menuView.addAction(self.actionShowTreeView)
    self.actionShowTreeView.setChecked(True)
    self.menuBar.addAction(self.menuView.menuAction())
    self.menuHelp = QMenu('&Help',self.menuBar)
    self.menuHelp.addAction(self.actionHelp)
    self.menuHelp.addAction(self.actionAbout)
    self.menuBar.addAction(self.menuHelp.menuAction())
    self.show()
    self.mapView.setFocus()

    # Initialize the tracks
    self.tracks.initialize(self.mapView.scene(), self.demTiles)

    # Perform the last initialization just after app.exec()
    QTimer.singleShot(0,self.onFinalizeInitialization)

    # in debug mode, launch self.test() in 1s
    if common.debug:
      self.timer = QTimer(self)
      self.timer.setSingleShot(True)
      self.timer.timeout.connect(self.test)
      self.timer.start(1000)

  ########################################################################
  ########################################################################

  def getConfigValue(self, key, sections=None):
    value = common.config.getValue(key, sections)
    if value is None:
      x =[]
      x[3]=5
      dlg = MessageBoxWithOk(TEXT_BAD_CONFIG, parent=self)
      dlg.exec()
      self.close()
    return value

  def getTrackMetrics(self, trackID, marker=None):
    return self.tracks.getTrackMetrics(trackID, marker)

  def getCenterLatLon(self):
    return self.mapView.scene().getVisibleSceneLatLonCenter()

  def setOpenedFile(self, filePath):
    # filePath: absolute path, or None if there is no opened file
    self.openedFile = filePath
    # display the file name in the title bar
    self.setWindowTitle(f"{APP_NAME} - {filePath.name}" if filePath
                        else APP_NAME)

  def getSelectedPosition(self):
    """
    Return the position in the list (from 1) of the selected track or point,
    0 if nothing is selected,
    '' if the list differs from the opened file: the position would be wrong
    """
    if self.openedFile is None or self.changeMade or self.severalFiles:
      return ''
    if not self.currentMarker:
      return 0
    trackIDs = self.treeView.getItemValueList()
    return trackIDs.index(self.currentMarker.trackID) + 1

  def loadFile(self, filePath):
    """
    Return True if the file has been loaded
    """
    QApplication.setOverrideCursor(QCursor(Qt.WaitCursor))

    severalFiles = bool(self.tracks.getTrackIds())
    trackIDList = self.tracks.importGPX(filePath)
    if not trackIDList: # unreadable or empty file
      QApplication.restoreOverrideCursor()
      return False
    self.severalFiles = severalFiles
    for trackID in trackIDList:
      self.treeView.appendItem(trackID)
    # same order as in the list
    self.tracks.reorderTracks(self.treeView.getItemValueList())
    self.updateTreeWidth(shrink=True)

    self.onTrackSelected(trackID)
    self.mapView.displayTrack(trackIDList, False)

    # absolute path, to be found again whatever the startup directory
    self.setOpenedFile(Path(filePath).resolve())
    self.previousDir = self.openedFile.parent

    QApplication.restoreOverrideCursor()
    return True

  def saveTracks(self, filePath=None, trackID=None):
    """
    trackID can be None, and ID or a list of ID
    if trackID is None => export all the tracks
    """
    if filePath is None:
      path = self.previousDir if self.previousDir else Path('.')
      rsl = QFileDialog.getSaveFileName(self,"Save track file",
              str(path.resolve()), "GPX Files (*.gpx)",
              options=QFileDialog.DontConfirmOverwrite)
      if rsl[0]:
        filePath = rsl[0]
      else:
        return
    saved = self.tracks.exportGPX(filePath, trackID)
    if saved and trackID is None:
      # all the tracks are saved
      self.changeMade = False
      self.severalFiles = False
      self.setOpenedFile(Path(filePath).resolve())

  def exportTracksToPDF(self, filePath=None, trackID=None):
    """
    trackID can be None, and ID or a list of ID
    if trackID is None => export all the tracks
    """
    if not filePath:
      path = self.previousDir if self.previousDir else Path('.')
      rsl = QFileDialog.getSaveFileName(self,"Export track(s) ",
              str(path.resolve()), "PDF Files (*.pdf)")
      if not rsl[0]:
        return
      else:
        filePath = rsl[0]

    bookletDlg = BookletDialog(self.mapTiles, self.demTiles, self.tracks,
                               filePath, trackID)
    bookletDlg.exec()

  def selectNextTrack(self):
    trackIDs = self.tracks.getTrackIds()
    if not self.currentMarker:
      idx = 0
    else:
      idx = (trackIDs.index(self.currentMarker.trackID)+1) % len(trackIDs)
    self.treeView.selectItem(trackIDs[idx])

  def checkDemAuth(self, username, passwd, demSource):
    QApplication.setOverrideCursor(QCursor(Qt.WaitCursor))
    error =  self.demTiles.checkAuth((username, passwd), demSource)
    QApplication.restoreOverrideCursor()
    return error

  def editSettings(self, displayedPage= None):
    mapSource = self.getConfigValue('mapSource')
    demSource = self.getConfigValue('demSource')
    demAuth = self.demTiles.getAuth()
    flatSpeed = self.getConfigValue('flatSpeed')
    dlg = Settings(displayedPage, parent=self)
    if dlg.exec(): # ok
      common.config.saveConfig()
      if self.getConfigValue('mapSource') != mapSource:
        # map source has changed -> flush and redraw
        self.mapTiles.flushTiles(True)
        self.mapView.scene().getSceneTiles()
        self.mapView.updateAttribution()
      if self.getConfigValue('demSource') != demSource:
        # dem source has changed -> flush
        self.demTiles.flushTiles(True)
        self.mapView.updateAttribution()
      if ( self.getConfigValue('demSource') != demSource
           or self.demTiles.getAuth() != demAuth ):
        # new source or credentials -> restart the downloads
        self.demTiles.onAuthChanged()
        self.tracks.requestMissingElevations()
        self.mapView.updateStatusBar()
      if self.getConfigValue('flatSpeed') != flatSpeed:
        # flat speed has changed -> update the times and the profile
        self.profileView.setFlatSpeed(self.getConfigValue('flatSpeed'))
        self.onFlatSpeedChanged(self.getConfigValue('flatSpeed'))
    else: # cancel
      pass

  def test(self):
    return
    self.exportTracksToPDF('test.pdf')
    QCoreApplication.instance().quit()
