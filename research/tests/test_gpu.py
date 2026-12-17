"""Verify that neural models cannot silently fall back to CPU."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from research.device import check_residency,require_cuda


class Accelerator(unittest.TestCase):
    def test_no_silent_cpu(self):
        fake=SimpleNamespace(version=SimpleNamespace(cuda=None),__file__="mock",__version__="cpu")
        with patch.dict("sys.modules",{"torch":fake}):
            with self.assertRaisesRegex(RuntimeError,"CUDA required"):
                require_cuda()

    def test_mixed_model_rejected(self):
        params=[SimpleNamespace(device="cuda:0"),SimpleNamespace(device="cpu")]
        model=SimpleNamespace(parameters=lambda: iter(params))
        with self.assertRaises(RuntimeError):
            check_residency(model,"cuda:0")
        params.pop()
        check_residency(model,"cuda:0")
