"""时间窗口情感趋势：发现「负面情绪是否正在上升」。

做法是把帖子按天分桶，统计每天的负面占比，再比较最近 window 天与此前
window 天的均值差；同时用最小二乘给出斜率，作为趋势方向的第二重证据。
"""

from __future__ import annotations

from collections import defaultdict

from .models import Post
from .sentiment import SentimentAnalyzer


def linear_slope(values: list[float]) -> float:
    """最小二乘线性回归斜率（纯标准库），不足两个点返回 0。"""
    n = len(values)
    if n < 2:
        return 0.0
    mx = (n - 1) / 2.0
    my = sum(values) / n
    numerator = sum((i - mx) * (v - my) for i, v in enumerate(values))
    denominator = sum((i - mx) ** 2 for i in range(n))
    return numerator / denominator if denominator else 0.0


class SentimentTrend:
    """基于日级桶的情感趋势检测。"""

    def __init__(self, analyzer: SentimentAnalyzer | None = None, window: int = 3) -> None:
        if window < 1:
            raise ValueError("window 至少为 1")
        self.analyzer = analyzer or SentimentAnalyzer()
        self.window = window

    def daily_buckets(self, posts: list[Post]) -> list[dict]:
        """按日期升序返回每日负面占比与平均情感分。"""
        grouped: dict[str, list[Post]] = defaultdict(list)
        for post in posts:
            grouped[post.ts.strftime("%Y-%m-%d")].append(post)

        buckets = []
        for day in sorted(grouped):
            items = grouped[day]
            scores = [self.analyzer.analyze(p.text).score for p in items]
            neg = sum(1 for p, s in zip(items, scores) if s < -0.15)
            buckets.append(
                {
                    "date": day,
                    "count": len(items),
                    "negative_ratio": round(neg / len(items), 4),
                    "avg_score": round(sum(scores) / len(scores), 4),
                }
            )
        return buckets

    def analyze(self, posts: list[Post]) -> dict:
        """比较前后两个窗口；数据不足时不误报。"""
        daily = self.daily_buckets(posts)
        need = self.window * 2
        result = {
            "daily": daily,
            "days": len(daily),
            "early_negative_ratio": 0.0,
            "recent_negative_ratio": 0.0,
            "delta": 0.0,
            "slope": round(linear_slope([d["negative_ratio"] for d in daily]), 4),
            "rising": False,
            "message": f"仅 {len(daily)} 天数据，不足 {need} 天，暂不判定趋势",
        }
        if len(daily) < need:
            return result

        early = [d["negative_ratio"] for d in daily[: self.window]]
        recent = [d["negative_ratio"] for d in daily[-self.window :]]
        early_avg = sum(early) / len(early)
        recent_avg = sum(recent) / len(recent)
        delta = round(recent_avg - early_avg, 4)
        result.update(
            {
                "early_negative_ratio": round(early_avg, 4),
                "recent_negative_ratio": round(recent_avg, 4),
                "delta": delta,
                "rising": delta > 0.15,
            }
        )
        if result["rising"]:
            result["message"] = (
                f"负面占比由 {early_avg:.0%} 升至 {recent_avg:.0%}，"
                f"上升 {delta:.0%}，触发预警"
            )
        else:
            result["message"] = f"负面占比变化 {delta:+.0%}，未触发预警"
        return result
