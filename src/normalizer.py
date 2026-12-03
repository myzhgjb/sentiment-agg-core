"""平台互动量归一化。

同一条「100 赞」在微博和小红书代表的热度并不相同：一是点赞/评论/转发的
含义不同，二是平台体量不同。这里用「行为权重 x 平台系数」换算成原始热度，
再用 log 压缩到 0-100，避免头部爆款把其他帖子全部压成 0。
"""

from __future__ import annotations

import math

from .models import Post

PLATFORM_WEIGHTS: dict[str, dict[str, float]] = {
    "weibo": {"like": 1.0, "comment": 2.0, "share": 3.0, "scale": 1.0},
    "zhihu": {"like": 1.2, "comment": 2.5, "share": 2.0, "scale": 1.3},
    "xhs": {"like": 1.5, "comment": 1.8, "share": 2.8, "scale": 1.1},
}


class PlatformNormalizer:
    """把各平台原始互动数换算成可横向比较的 0-100 热度分。"""

    def __init__(self, reference: float = 20_000.0) -> None:
        if reference <= 0:
            raise ValueError("reference 必须为正数")
        self.reference = reference
        self._denominator = math.log1p(reference)

    def weights_for(self, platform: str) -> dict[str, float]:
        if platform not in PLATFORM_WEIGHTS:
            raise ValueError(f"未知平台权重配置: {platform}")
        return PLATFORM_WEIGHTS[platform]

    def raw_score(self, post: Post) -> float:
        """加权后的原始热度（未经 log 压缩）。"""
        w = self.weights_for(post.platform)
        raw = (
            post.likes * w["like"]
            + post.comments * w["comment"]
            + post.shares * w["share"]
        ) * w["scale"]
        return round(raw, 3)

    def normalize(self, post: Post) -> float:
        """log 压缩到 0-100，超过参考值截断为 100。"""
        score = 100.0 * math.log1p(max(0.0, self.raw_score(post))) / self._denominator
        return round(min(100.0, score), 2)

    def normalize_many(self, posts: list[Post]) -> list[tuple[Post, float]]:
        return [(p, self.normalize(p)) for p in posts]

    def rank(self, posts: list[Post]) -> list[tuple[Post, float]]:
        """按归一化热度降序排列，供热门帖榜单使用。"""
        return sorted(self.normalize_many(posts), key=lambda item: item[1], reverse=True)
