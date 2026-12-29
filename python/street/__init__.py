# SPDX-License-Identifier: GPL-3.0-or-later
"""Ordinary Japanese houses along a road, from the lot to the window sill."""
import random


def chance(seed, topic):
    """Random numbers of one decision; other decisions and lots never shift them."""
    return random.Random(f'{seed}/{topic}')
