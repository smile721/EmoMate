"""可关闭的轻量情绪分类器。

分类器只判断 ``target_user_turn_id`` 对应的当前用户发言，不读取未来回复，
也不使用画像或长期记忆推断当前情绪。模型由官方训练集离线训练得到，推理时
仅依赖 NumPy；关闭开关后返回 ``None``，调用方可以完整复现旧逻辑。
"""

from __future__ import annotations

from collections import Counter
from functools import lru_cache
import math
import re
from pathlib import Path
from typing import Any
import zlib

EMOTION_LABELS = (
    "joy", "gratitude", "relaxed", "care", "pride", "neutral", "surprise",
    "mixed", "sadness", "loneliness", "anxiety", "anger", "fear", "disgust",
    "shame", "helplessness",
)

def _default_model_path() -> Path:
    """兼容放在 ``participant/src`` 或直接放在 ``participant`` 两种集成方式。"""
    source_file = Path(__file__).resolve()
    candidates = (
        source_file.parents[1] / "models" / "emotion_centroid_v1.npz",
        source_file.parent / "models" / "emotion_centroid_v1.npz",
    )
    return next((path for path in candidates if path.is_file()), candidates[0])


DEFAULT_MODEL_PATH = _default_model_path()
_WHITESPACE_RE = re.compile(r"\s+")


def target_user_text(history: list[dict[str, Any]], target_user_turn_id: int | None) -> str:
    """严格定位当前用户发言；没有目标轮次时回退到最后一条用户消息。"""
    if target_user_turn_id is not None:
        matches = [
            str(turn.get("content", "")).strip()
            for turn in history
            if turn.get("role") == "user"
            and int(turn.get("turn_id", -1)) == int(target_user_turn_id)
        ]
        if len(matches) != 1:
            raise ValueError("target_user_turn_id 无法唯一定位用户发言")
        return matches[0]
    users = [str(turn.get("content", "")).strip() for turn in history if turn.get("role") == "user"]
    return users[-1] if users else ""


def _hashed_features(text: str, dimension: int, ngram_min: int, ngram_max: int) -> Counter[int]:
    """把中文字符 n-gram 映射到固定维度，保证训练与离线推理完全一致。"""
    normalized = _WHITESPACE_RE.sub("", text.lower())
    features: Counter[int] = Counter()
    for width in range(ngram_min, ngram_max + 1):
        for start in range(max(0, len(normalized) - width + 1)):
            ngram = normalized[start:start + width]
            features[zlib.crc32(ngram.encode("utf-8")) % dimension] += 1
    return features


class CentroidEmotionClassifier:
    """使用字符 TF-IDF 与类别中心余弦相似度进行 16 类分类。"""

    def __init__(self, model_path: str | Path = DEFAULT_MODEL_PATH) -> None:
        try:
            import numpy as np
        except ImportError as exc:  # pragma: no cover - 由最终比赛环境决定
            raise RuntimeError("启用 centroid 分类器需要 NumPy") from exc

        path = Path(model_path)
        if not path.is_file():
            raise FileNotFoundError(f"情绪分类模型不存在: {path}")
        payload = np.load(path, allow_pickle=False)
        self.np = np
        self.model_path = path
        self.labels = tuple(str(value) for value in payload["labels"].tolist())
        if set(self.labels) != set(EMOTION_LABELS):
            raise ValueError("分类模型标签集合与官方 16 类不一致")
        self.centroids = payload["centroids"].astype(np.float32, copy=False)
        self.idf = payload["idf"].astype(np.float32, copy=False)
        self.dimension = int(payload["dimension"][0])
        self.ngram_min = int(payload["ngram_min"][0])
        self.ngram_max = int(payload["ngram_max"][0])
        self.calibration_mean = payload["calibration_mean"].astype(np.float32, copy=False)
        self.calibration_std = payload["calibration_std"].astype(np.float32, copy=False)
        self.calibration_weights = payload["calibration_weights"].astype(np.float32, copy=False)
        self.calibration_bias = payload["calibration_bias"].astype(np.float32, copy=False)
        if self.centroids.shape != (len(self.labels), self.dimension):
            raise ValueError("分类模型矩阵形状不合法")
        if self.idf.shape != (self.dimension,):
            raise ValueError("分类模型 IDF 形状不合法")

    def predict_with_scores(self, text: str, *, balanced: bool = False) -> tuple[str, dict[str, float]]:
        features = _hashed_features(
            text, self.dimension, self.ngram_min, self.ngram_max,
        )
        if not features:
            return "neutral", {label: 0.0 for label in self.labels}
        indices = self.np.fromiter(features.keys(), dtype=self.np.int64)
        values = self.np.fromiter(
            (1.0 + math.log(count) for count in features.values()),
            dtype=self.np.float32,
        )
        values *= self.idf[indices]
        norm = float(self.np.linalg.norm(values))
        if norm:
            values /= norm
        raw_scores = self.centroids[:, indices] @ values
        if balanced:
            normalized = (raw_scores - self.calibration_mean) / self.calibration_std
            final_scores = normalized @ self.calibration_weights + self.calibration_bias
        else:
            final_scores = raw_scores
        best_index = int(self.np.argmax(final_scores))
        scores = {label: float(final_scores[index]) for index, label in enumerate(self.labels)}
        return self.labels[best_index], scores

    def predict(self, text: str, *, balanced: bool = False) -> str:
        return self.predict_with_scores(text, balanced=balanced)[0]


@lru_cache(maxsize=4)
def load_emotion_classifier(model_path: str = str(DEFAULT_MODEL_PATH)) -> CentroidEmotionClassifier:
    """缓存模型，避免批量推理时每条样本重复读取磁盘。"""
    return CentroidEmotionClassifier(model_path)


def classify_emotion(
    history: list[dict[str, Any]],
    target_user_turn_id: int | None,
    *,
    mode: str = "off",
    model_path: str | Path = DEFAULT_MODEL_PATH,
) -> str | None:
    """统一开关接口。

    ``off`` 返回 ``None``；``centroid`` 按公开验证集自然分布预测；
    ``centroid_balanced`` 使用仅由训练集拟合的类别均衡校准，适合均衡评测集。
    """
    if mode == "off":
        return None
    if mode not in {"centroid", "centroid_balanced"}:
        raise ValueError("emotion classifier mode 只允许 off、centroid 或 centroid_balanced")
    text = target_user_text(history, target_user_turn_id)
    return load_emotion_classifier(str(Path(model_path))).predict(
        text, balanced=mode == "centroid_balanced",
    )
