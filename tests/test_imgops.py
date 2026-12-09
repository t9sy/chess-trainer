import numpy as np

import imgops


def test_fill_holes_and_largest_component():
    a = np.zeros((20, 20), bool)
    a[2:12, 2:12] = True
    a[5:8, 5:8] = False            # Loch
    a[15:17, 15:17] = True         # kleine zweite Fläche
    filled = imgops.fill_holes(a)
    assert filled[6, 6] and filled[16, 16]
    big = imgops.largest_component(filled)
    assert big[6, 6] and not big[16, 16]


def test_dilate_erode_roundtrip():
    a = np.zeros((15, 15), bool)
    a[5:10, 5:10] = True
    assert imgops.dilate(a).sum() > a.sum()
    assert (imgops.erode(imgops.dilate(a)) == a).all()
