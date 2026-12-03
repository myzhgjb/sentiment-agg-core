"""舆情全景报告：把话题、情感、热度、预警拼成一份结构化输出。"""

from __future__ import annotations

from collections import Counter

from .models import Post
from .normalizer import PlatformNormalizer
from .sentiment import SentimentAnalyzer
from .topics import TopicSummary


class AggregationReport:
    """生成可打印、可序列化的聚合报告。"""

    def build(
        self,
        posts: list[Post],
        summaries: list[TopicSummary],
        trend_map: dict[str, dict],
        analyzer: SentimentAnalyzer,
        normalizer: PlatformNormalizer,
    ) -> dict:
        if not posts:
            return {"overview": {"total_posts": 0}, "warnings": ["无帖子数据"], "topics": []}

        results = [analyzer.analyze(p.text) for p in posts]
        labels = Counter(r.label for r in results)
        platform_counts = Counter(p.platform for p in posts)
        platform_heat: dict[str, list[float]] = {}
        for post in posts:
            platform_heat.setdefault(post.platform, []).append(normalizer.normalize(post))

        hot_posts = []
        for post, heat in normalizer.rank(posts)[:5]:
            sentiment = analyzer.analyze(post.text)
            hot_posts.append(
                {
                    "post_id": post.post_id,
                    "platform": post.platform,
                    "topic": post.topic,
                    "text": post.text[:24],
                    "heat": heat,
                    "sentiment": sentiment.label,
                }
            )

        warnings: list[str] = []
        for name, trend in trend_map.items():
            if trend.get("rising"):
                warnings.append(f"【负面趋势】话题「{name}」: {trend['message']}")
        for summary in summaries:
            if summary.negative_ratio > 0.5:
                warnings.append(
                    f"【负面占比高】话题「{summary.topic}」负面占 {summary.negative_ratio:.0%}"
                )
            if summary.total_posts < 3:
                warnings.append(f"【样本不足】话题「{summary.topic}」仅 {summary.total_posts} 条帖子")
        if not warnings:
            warnings.append("未发现明显风险，舆情整体平稳")

        return {
            "overview": {
                "total_posts": len(posts),
                "total_topics": len(summaries),
                "overall_sentiment": round(sum(r.score for r in results) / len(results), 4),
                "positive": labels["positive"],
                "neutral": labels["neutral"],
                "negative": labels["negative"],
                "platform_counts": dict(platform_counts),
            },
            "topics": [s.to_dict() for s in summaries],
            "platform_distribution": {
                platform: {
                    "posts": count,
                    "avg_heat": round(sum(platform_heat[platform]) / count, 2),
                }
                for platform, count in platform_counts.items()
            },
            "hot_posts": hot_posts,
            "warnings": warnings,
            "chart_data": [
                {
                    "label": s.topic,
                    "positive": s.positive,
                    "neutral": s.neutral,
                    "negative": s.negative,
                    "heat": s.heat,
                }
                for s in summaries
            ],
        }

    def render(self, report: dict) -> str:
        """把报告渲染成终端友好的中文文本。"""
        lines: list[str] = []
        ov = report["overview"]
        lines.append("--- 舆情全景报告 ---")
        lines.append(
            f"总览: 帖子 {ov['total_posts']} 条 / 话题 {ov['total_topics']} 个 / "
            f"整体情感 {ov['overall_sentiment']:+.4f}"
        )
        lines.append(
            f"情感占比: 正面 {ov['positive']} / 中性 {ov['neutral']} / 负面 {ov['negative']}"
        )
        lines.append("\n[话题画像] 按热度降序")
        for item in report["topics"]:
            lines.append(
                f"  · {item['topic']}: 帖子 {item['total_posts']} | "
                f"正/中/负 = {item['positive']}/{item['neutral']}/{item['negative']} | "
                f"负面占比 {item['negative_ratio']:.0%} | 平均情感 {item['avg_sentiment']:+.4f}"
            )
            lines.append(f"    热度 {item['heat']:.2f} | 平台 {item['platform_counts']}")
        lines.append("\n[平台分布]")
        for platform, info in report["platform_distribution"].items():
            lines.append(f"  · {platform}: {info['posts']} 条, 平均热度 {info['avg_heat']:.2f}")
        lines.append("\n[热门帖 TOP5] 平台归一化热度")
        for idx, post in enumerate(report["hot_posts"], 1):
            lines.append(
                f"  {idx}. [{post['platform']}] {post['post_id']} 热度 {post['heat']:.2f} "
                f"({post['sentiment']}) {post['text']}"
            )
        lines.append("\n[风险预警]")
        for warning in report["warnings"]:
            lines.append(f"  ! {warning}")
        return "\n".join(lines)
