"""EmoMate 正式候选：独立情绪分类器。"""

from .emotion_classifier import (
    CentroidEmotionClassifier,
    EMOTION_LABELS,
    classify_emotion,
)

__all__ = ["CentroidEmotionClassifier", "EMOTION_LABELS", "classify_emotion"]
