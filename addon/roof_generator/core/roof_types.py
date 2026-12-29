# SPDX-License-Identifier: GPL-3.0-or-later
"""What each roof type asks of the ends and slopes of one common model."""
from dataclasses import dataclass


@dataclass(frozen=True)
class RoofType:
    label: str
    # Ends that can be gables are selected; otherwise every edge is an eave.
    ends: bool = False
    # A selected end starts as a gable, and changes on the way or not.
    gable_first: bool = True
    changes: bool = False
    # All slopes change their pitch at one height.
    fold: bool = False
    # The whole roof is one plane.
    plane: bool = False


ROOF_TYPES = {
    'gable': RoofType('Gable', ends=True),
    'hip': RoofType('Hip'),
    'dutch_gable': RoofType('Dutch gable', ends=True, gable_first=False, changes=True),
    'half_hip': RoofType('Half-hip', ends=True, changes=True),
    'gambrel': RoofType('Gambrel', ends=True, fold=True),
    'mansard': RoofType('Mansard', fold=True),
    'shed': RoofType('Shed', plane=True),
    'flat': RoofType('Flat', plane=True),
}
