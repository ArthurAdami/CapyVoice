"""Stub de faster_whisper para testes headless (sem download de modelo)."""


class _Word:
    def __init__(self, word, start, end):
        self.word = word
        self.start = start
        self.end = end


class _Segment:
    def __init__(self, text, words=None):
        self.text = text
        self.words = words or []


class _Info:
    language = "pt"
    language_probability = 0.99


class WhisperModel:
    # Texto que os testes podem sobrescrever para simular saída
    fake_text = "texto transcrito de teste"

    def __init__(self, model_size, device="cpu", compute_type="int8", **k):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type

    def transcribe(self, audio, language=None, beam_size=1, vad_filter=True,
                   vad_parameters=None, without_timestamps=True,
                   word_timestamps=False, **k):
        if word_timestamps:
            words = [_Word(w, i * 0.5, i * 0.5 + 0.4)
                     for i, w in enumerate(self.fake_text.split())]
            seg = _Segment(self.fake_text, words)
        else:
            seg = _Segment(self.fake_text)
        return [seg], _Info()
