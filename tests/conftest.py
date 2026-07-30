import os
import sys
from types import SimpleNamespace

import numpy as np
import pytest


class ArrayTensor:
    def __init__(self, array):
        self._array = np.asarray(array)

    @property
    def shape(self):
        return self._array.shape

    @property
    def dtype(self):
        return self._array.dtype

    def __getitem__(self, item):
        return ArrayTensor(self._array[item])

    def detach(self):
        return self

    def cpu(self):
        return self

    def numpy(self):
        return self._array

    def unsqueeze(self, axis):
        return ArrayTensor(np.expand_dims(self._array, axis))

    def min(self):
        return self._array.min()

    def max(self):
        return self._array.max()


try:
    import torch  # type: ignore[import-not-found]  # noqa: F401
except ImportError:
    sys.modules["torch"] = SimpleNamespace(from_numpy=ArrayTensor, Tensor=ArrayTensor, float32=np.float32)

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture
def array_tensor():
    return ArrayTensor
