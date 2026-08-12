"""Stub de sounddevice para testes headless (sem PortAudio/microfone)."""
import numpy as _np


class InputStream:
    def __init__(self, samplerate=16000, channels=1, dtype=_np.float32,
                 blocksize=1024, callback=None):
        self.samplerate = samplerate
        self.channels = channels
        self.dtype = dtype
        self.blocksize = blocksize
        self.callback = callback
        self._started = False

    def start(self):
        self._started = True

    def stop(self):
        self._started = False

    def close(self):
        self._started = False

    # Helper de teste: injeta um bloco de áudio como o PortAudio faria
    def _feed(self, block):
        if self.callback:
            self.callback(block, len(block), None, None)


def query_devices(*a, **k):
    return []


def default(*a, **k):
    return None
