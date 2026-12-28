"""SenseVoice ONNX inference runtime, vendored from CapsWriter-Offline (MIT)."""
import logging
logger = logging.getLogger("yuluo.inference")
from .schema import ASREngineConfig, TranscriptionResult, RecognitionResult, Timings
from .audio import NumPyMelExtractor, load_audio
__all__ = ["SenseVoiceInference", "NumPyMelExtractor", "load_audio", "ASREngineConfig", "TranscriptionResult", "RecognitionResult", "Timings"]
def __getattr__(name):
    if name == "SenseVoiceInference":
        from .engine import SenseVoiceInference
        return SenseVoiceInference
    raise AttributeError(name)
