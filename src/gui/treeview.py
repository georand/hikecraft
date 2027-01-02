# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from PySide6.QtWidgets import (QApplication, QTreeView, QMenu, QStyle )
from PySide6.QtGui import (QStandardItemModel, QStandardItem, QAction,)
from PySide6.QtCore import (Qt, Signal, QModelIndex,
                            QItemSelectionModel, QItemSelection,
                            QItemSelectionRange, )

class TreeModel(QStandardItemModel):
  def data(self, index, role=Qt.DisplayRole):
    # the tooltip displays the full name, which may be cut in the list
    if role == Qt.ToolTipRole:
      role = Qt.DisplayRole
    return super().data(index, role)

  def supportedDragActions(self):
    return Qt.MoveAction

  def supportedDropActions(self):
    return Qt.MoveAction

  def dropMimeData(self, data, action, row, column, parentIndex):
    # Prevent dropping at the invisible root or outside parents
    if not parentIndex.isValid() or row < 0 or column < 0:
      return False
    return super().dropMimeData(data, action, row, column, parentIndex)

class TreeView(QTreeView):
  def __init__(self, parent = None):
    super().__init__(parent = parent)
    self.mainWindow = self.parent()

    self.setHeaderHidden(True)
    # the names often differ only by their end
    self.setTextElideMode(Qt.ElideMiddle)

    self.setDragEnabled(True)
    self.setAcceptDrops(True)
    self.setDropIndicatorShown(True)
    self.setDragDropMode(QTreeView.InternalMove)

    self.setModel(self._createModel())

    self.setSelectionMode(QTreeView.ExtendedSelection)

    self.selectionModel().selectionChanged.connect(self.onItemSelected)
    self.model().itemChanged.connect(self.onItemChanged)

    self.expandAll()

  def _createModel(self) -> TreeModel:
    model = TreeModel()
    self.points = QStandardItem("Points")
    self.tracks = QStandardItem("Tracks")
    for e in [self.tracks, self.points]: # display order
      e.setFlags(self.points.flags() & ~Qt.ItemIsEditable
                 & ~Qt.ItemIsDragEnabled)
      e.setData(0, Qt.UserRole)
      model.appendRow(e)
    return model

  def appendItem(self, trackID):
    tracks = self.mainWindow.tracks
    item = QStandardItem(tracks.getName(trackID))
    item.setData(trackID, Qt.UserRole)
    item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled | Qt.ItemIsEditable
                  | Qt.ItemIsDragEnabled | Qt.ItemNeverHasChildren)

    nbtrackPoints = tracks.getNbTrackPoints(trackID)
    parent = self.tracks if  nbtrackPoints > 1 else self.points
    parentIdx = self.model().indexFromItem(parent)
    parent.appendRow(item)
    self.expand(parentIdx)
    self.selectItem(trackID, False)

  def removeItem(self, trackID=None):
    model = self.model()
    if trackID is None:
      # selected item to be deleted
      sel = self.selectionModel().selectedIndexes()
      if not sel:
          return
      idx = sel[0]
      item = self.model().itemFromIndex(idx)
    else:
      # trackID item to be deleted
      item = self.findItemByUserRole(trackID)
      if item is None:
          return
      idx = self.model().indexFromItem(item)

    # do not remove the top level items
    if item is self.points or item is self.tracks:
      return

    # remove
    parent = item.parent()
    rowToRemove = idx.row()
    # prevent removeRow to select next item
    self.setSelectionMode(self.SelectionMode.NoSelection)
    # use model.removeRow to ensure proper signaling (for display)
    self.model().removeRow(rowToRemove, self.model().indexFromItem(parent))
    self.setSelectionMode(QTreeView.ExtendedSelection)
    #self.SelectionMode.SingleSelection)

  def selectItem(self, trackID, notifyMainWindow = True):
    item = self.findItemByUserRole(trackID)
    if item is None:
      return
    if not notifyMainWindow:
      self.selectionModel().selectionChanged.disconnect(
        self.onItemSelected)
    idx = self.model().indexFromItem(item)
    selModel = self.selectionModel()
    selModel.clearSelection()
    selModel.select(idx,
        QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows)
    self.setCurrentIndex(idx)
    if not notifyMainWindow:
      self.selectionModel().selectionChanged.connect(
        self.onItemSelected)
    self.scrollTo(idx, hint=QTreeView.PositionAtCenter)

  def renameItem(self, trackID, name):
    item = self.findItemByUserRole(trackID)
    if item is None or item.text() == name:
      return
    # the main window already knows the new name
    self.model().itemChanged.disconnect(self.onItemChanged)
    item.setText(name)
    self.model().itemChanged.connect(self.onItemChanged)

  def unselectItems(self):
    self.clearSelection()

  def changeParent(self, trackID):
    item = self.findItemByUserRole(trackID)
    if not item:
      return False
    parent = item.parent()
    newParent = self.tracks if parent == self.points else self.points
    rowToMove = self.model().indexFromItem(item).row()
    items = parent.takeRow(rowToMove)
    if not items:
      return False
    newParent.appendRow(items)
    self.selectItem(trackID, True)
    self.mainWindow.trackReorder.emit(self.getItemValueList())
    return True

  def onItemSelected(self, selected, deselected):
    indexes = selected.indexes()
    if not indexes:
      return

    item = self.model().itemFromIndex(indexes[0])
    if item:
      self.mainWindow.trackSelected.emit(item.data(Qt.UserRole))

  def onItemChanged(self, item):
    newName = item.text()
    sel = self.selectionModel().selectedIndexes()
    if not sel:
      return
    idx = sel[0]
    item = self.model().itemFromIndex(idx)
    self.mainWindow.trackRename.emit(item.data(Qt.UserRole), newName)

  def onSaveAll(self):
    indexes = self.selectedIndexes()
    if indexes:
      index = indexes[0]
      model = self.model()
      trackIDs = []
      for i in range(model.rowCount(index)):
        childIndex = model.index(i, 0, index)
        trackIDs.append(model.itemFromIndex(childIndex).data(Qt.UserRole))
      self.mainWindow.trackSave.emit(trackIDs)

  def onRemoveAll(self):
    indexes = self.selectedIndexes()
    if indexes:
      index = indexes[0]
      model = self.model()
      trackIDs = []
      for i in range(model.rowCount(index), 0, -1):
        childIndex = model.index(i - 1, 0, index)
        trackIDs.append(model.itemFromIndex(childIndex).data(Qt.UserRole))
      self.mainWindow.trackDelete.emit(trackIDs)

  def onSaveItem(self):
    sel = self.selectionModel().selectedIndexes()
    if not sel:
      return
    idx = sel[0]
    item = self.model().itemFromIndex(idx)
    self.mainWindow.trackSave.emit(item.data(Qt.UserRole))

  def onRemoveItem(self):
    sel = self.selectionModel().selectedIndexes()
    if not sel:
      return
    idx = sel[0]
    item = self.model().itemFromIndex(idx)
    self.mainWindow.trackDelete.emit(item.data(Qt.UserRole))

  def onExportAllToPDF(self):
    self.mainWindow.trackExportToPDF.emit(None) # None: all the tracks

  def onExportTrackToPDF(self):
    idx = self.currentIndex()
    if not idx.isValid():
      return
    self.mainWindow.trackExportToPDF.emit(idx.data(Qt.UserRole))

  def dragMoveEvent(self, event):
    # prevent a drag on another parent
    selected = self.selectedIndexes()
    if not selected:
        return super().dragMoveEvent(event)

    srcIdx = selected[0]
    srcParent = srcIdx.parent()
    tgtIdx = self.indexAt(event.position().toPoint())
    tgtParent = tgtIdx.parent()

    if srcParent == tgtParent:
      super().dragMoveEvent(event)
    else:
      event.ignore()

  def startDrag(self, supportedActions):
    super().startDrag(supportedActions)
    # the drag is over and the moved item removed from its previous position
    self.mainWindow.trackReorder.emit(self.getItemValueList())

  def keyPressEvent(self, event):
    if event.key() == Qt.Key_Delete:
      idx= self.currentIndex()
      if idx:
        item = self.model().itemFromIndex(idx)
        if not (item is self.points or item is self.tracks):
          trackID = item.data(Qt.UserRole)
          self.mainWindow.trackDelete.emit(trackID)
    elif event.key() == Qt.Key_A:
        self.mainWindow.trackReorder.emit(self.getItemValueList())
    else:
      super().keyPressEvent(event)

  def initViewItemOption(self, option):
    super().initViewItemOption(option)
    # keep the same highlight color when the focus is on the map or the profile
    if self.isActiveWindow():
      option.state |= QStyle.State_Active

  def contextMenuEvent(self, event):
    idx = self.indexAt(event.pos())
    if idx.isValid() and not self.selectionModel().isSelected(idx):
      # clicking "Tracks" or "Points" unselects the current track, and then
      # the whole list: select the clicked item again
      self.selectionModel().select(idx, QItemSelectionModel.ClearAndSelect)
    sel = self.selectionModel().selectedIndexes()
    if not sel:
      return

    item = self.model().itemFromIndex(sel[0])
    contextMenu = QMenu(self)

    if item is self.points or item is self.tracks:
      action = QAction("Save All As...", self)
      action.triggered.connect(self.onSaveAll)
      contextMenu.addAction(action)
      action = QAction("Remove All", self)
      action.triggered.connect(self.onRemoveAll)
      contextMenu.addAction(action)
      if item is self.tracks:
        action = QAction("Export All as PDF", self)
        action.triggered.connect(self.onExportAllToPDF)
        action.setEnabled(self.tracks.hasChildren())
        contextMenu.addAction(action)
    else:
      isTrack = item.parent() is self.tracks # else a single point
      if isTrack:
        action = QAction("Save As...", self)
        action.triggered.connect(self.onSaveItem)
        contextMenu.addAction(action)
      action = QAction("Delete Item", self)
      action.triggered.connect(self.onRemoveItem)
      contextMenu.addAction(action)
      if isTrack:
        action = QAction("Export Item as PDF", self)
        action.triggered.connect(self.onExportTrackToPDF)
        contextMenu.addAction(action)

    contextMenu.exec(event.globalPos())

  def getBestWidgetWidth(self):
    cols = self.model().columnCount(self.rootIndex())
    width = sum(self.sizeHintForColumn(c) for c in range(cols))

    # Add frame margins
    width += self.frameWidth() * 2

    # If a vertical scrollbar is visible, include its width
    if self.verticalScrollBar().isVisible():
        width += self.verticalScrollBar().width()

    return width

  def getItemValueList(self):
    model = self.model()
    result = []

    def recurse(parent_index: QModelIndex):
      for row in range(model.rowCount(parent_index)):
        idx = model.index(row, 0, parent_index)
        if model.rowCount(idx) == 0:
          if idx.parent().isValid():
            result.append(idx.data(Qt.UserRole))
        else:
          recurse(idx)

    recurse(QModelIndex())
    return result

  def findItemByUserRole(self, value):
    root = self.model().invisibleRootItem()

    def recurse(parent):
      for row in range(parent.rowCount()):
        child = parent.child(row)
        if child.data(Qt.UserRole) == value:
            return child
        found = recurse(child)
        if found:
            return found
      return None

    return recurse(root)
