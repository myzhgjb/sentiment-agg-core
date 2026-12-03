"""话题聚合层：把零散帖子按话题汇总成情感分布与热度画像。"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .models import Post
from .normalizer import PlatformNormalizer
from .sentiment import SentimentAnalyzer


@dataclass
class TopicSummary:
    """单个话题的全景画像。"""

    topic: str
    total_posts: int
    positive: int
    neutral: int
    negative: int
    positive_ratio: float
    negative_ratio: float
    avg_sentiment: float
    heat: float
    platform_counts: dict[str, int] = field(default_factory=dict)
    top_posts: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "topic": self.topic,
            "total_posts": self.total_posts,
            "positive": self.positive,
            "neutral": self.neutral,
            "negative": self.negative,
            "positive_ratio": self.positive_ratio,
            "negative_ratio": self.negative_ratio,
            "avg_sentiment": self.avg_sentiment,
            "heat": self.heat,
            "platform_counts": self.platform_counts,
            "top_posts": self.top_posts,
        }


class TopicTracker:
    """依赖情感分析器与平台归一化器，输出按热度降序的话题摘要。"""

    def __init__(
        self,
        analyzer: SentimentAnalyzer | None = None,
        normalizer: PlatformNormalizer | None = None,
    ) -> None:
        self.analyzer = analyzer or SentimentAnalyzer()
        self.normalizer = normalizer or PlatformNormalizer()

    def summarize(self, posts: list[Post]) -> list[TopicSummary]:
        """按话题聚合；空输入返回空列表。"""
        buckets: dict[str, list[Post]] = {}
        for post in posts:
            buckets.setdefault(post.topic, []).append(post)

        summaries: list[TopicSummary] = []
        for topic, items in buckets.items():
            results = [self.analyzer.analyze(p.text) for p in items]
            labels = Counter(r.label for r in results)
            total = len(items)
            heat = round(sum(self.normalizer.normalize(p) for p in items), 2)
            ranked = self.normalizer.rank(items)[:3]
            summaries.append(
                TopicSummary(
                    topic=topic,
                    total_posts=total,
                    positive=labels["positive"],
                    neutral=labels["neutral"],
                    negative=labels["negative"],
                    positive_ratio=round(labels["positive"] / total, 4),
                    negative_ratio=round(labels["negative"] / total, 4),
                    avg_sentiment=round(sum(r.score for r in results) / total, 4),
                    heat=heat,
                    platform_counts=dict(Counter(p.platform for p in items)),
                    top_posts=[p.post_id for p, _ in ranked],
                )
            )
        return sorted(summaries, key=lambda s: s.heat, reverse=True)

    def summarize_store(self, store) -> list[TopicSummary]:
        """便捷方法：直接聚合整个 PostStore。"""
        return self.summarize(store.all())
