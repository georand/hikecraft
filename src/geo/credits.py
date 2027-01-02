# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from utils import common
from settings import *

def getCredits(complete=False):
  '''
  credits of the current sources: a line for the map, a line for the elevations
  complete: use the complete wording, for the exported documents
  '''
  key = 'notice' if complete else 'attribution'
  mapSource = MAP_SOURCES[common.config.getValue('mapSource')]
  demSource = DEM_SOURCES[common.config.getValue('demSource')]
  elevations = [demSource[key]]
  # relief drawn on the map, the source can be the same as for the profile
  if mapSource['elevation'] and mapSource['elevation'] not in elevations:
    elevations.append(mapSource['elevation'])
  return mapSource[key] + '\nElevation data: ' + ' | '.join(elevations)
