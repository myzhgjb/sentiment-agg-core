"""CLI 演示入口：灌数据 -> 情感分析 -> 话题聚合 -> 趋势检测 -> 舆情报告。

用法：
  python -m src.cli demo   # 跑完整演示（默认）
  python -m src.cli score  # 单独试几个情感分析用例
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta

from .normalizer import PlatformNormalizer
from .report import AggregationReport
from .sentiment import SentimentAnalyzer
from .store import PostStore
from .topics import TopicTracker
from .trend import SentimentTrend

# (平台, 话题, 文本, 第几天, 点赞, 评论, 转发)
SEED_POSTS: list[tuple[str, str, str, int, int, int, int]] = [
    ("weibo", "AI 大模型", "这个国产大模型非常强大，我很喜欢，推荐大家试试", 1, 1200, 300, 80),
    ("zhihu", "AI 大模型", "从技术指标看，这一版有明显突破，表现稳定", 1, 800, 240, 60),
    ("xhs", "AI 大模型", "实测很方便，回答清晰，值得好评", 2, 600, 120, 40),
    ("weibo", "AI 大模型", "新模型发布后体验流畅，网友称赞不断", 2, 950, 180, 55),
    ("zhihu", "AI 大模型", "这次升级并不算好，提升有限", 3, 420, 160, 30),
    ("xhs", "AI 大模型", "有点失望，复杂问题仍然卡顿", 3, 300, 90, 18),
    ("weibo", "AI 大模型", "这次更新非常糟糕，很多功能难用，客服冷漠", 4, 1500, 620, 210),
    ("zhihu", "AI 大模型", "数据泄露风险被曝光，用户对虚假宣传非常不满", 5, 2100, 950, 480),
    ("xhs", "AI 大模型", "太坑了，涨价之后体验反而下降，后悔推荐", 6, 1300, 540, 190),
    ("weibo", "新能源汽车", "新车续航提升明显，性价比高，非常满意", 1, 700, 150, 50),
    ("xhs", "新能源汽车", "外观漂亮，驾驶流畅，朋友都说值得", 2, 880, 200, 75),
    ("zhihu", "新能源汽车", "电池安全技术有突破，整体表现靠谱", 3, 540, 180, 45),
    ("weibo", "新能源汽车", "售后投诉变多，维修等待时间长，体验很差", 4, 760, 310, 95),
    ("xhs", "新能源汽车", "门店服务友好，但交付延迟，有点不满", 5, 460, 130, 35),
    ("zhihu", "新能源汽车", "整体满意，智能化水平领先，推荐购买", 6, 620, 210, 60),
    ("weibo", "智能手机", "新机影像非常强大，样张漂亮，我很喜欢", 1, 1100, 260, 90),
    ("xhs", "智能手机", "手感好，系统流畅，颜色也很漂亮", 2, 720, 180, 65),
    ("zhihu", "智能手机", "性能提升有限，价格偏贵，不算惊喜", 3, 390, 140, 28),
    ("weibo", "智能手机", "发热和卡顿问题被吐槽，用户不满增加", 4, 830, 350, 110),
    ("xhs", "智能手机", "不推荐，电池续航很差，充电也慢", 5, 590, 220, 70),
    ("zhihu", "智能手机", "系统更新后稳定性改善，体验不错", 6, 480, 160, 42),
    ("weibo", "AI 大模型", "有分析师认为长期增长依然值得期待", 6, 340, 90, 25),
    ("xhs", "新能源汽车", "小区充电桩太少，充电不太方便", 6, 280, 75, 20),
    ("zhihu", "智能手机", "屏幕显示清晰，售后响应比较高效", 6, 310, 85, 22),
]


def build_demo_store() -> PostStore:
    """按种子数据构造一个可复现的帖子仓库。"""
    store = PostStore()
    base = datetime(2026, 6, 1, 9, 0)
    for index, (platform, topic, text, day, likes, comments, shares) in enumerate(SEED_POSTS):
        store.add(
            platform=platform,
            topic=topic,
            text=text,
            ts=base + timedelta(days=day - 1, minutes=index * 11),
            likes=likes,
            comments=comments,
            shares=shares,
            author=f"用户{index + 1:02d}",
        )
    return store


def demo() -> None:
    print("=" * 60)
    print("sentiment-agg-core — 多平台舆情情感聚合演示")
    print("=" * 60)

    analyzer = SentimentAnalyzer()
    normalizer = PlatformNormalizer()
    store = build_demo_store()
    posts = store.all()

    print("\n[1] 灌入模拟帖子（weibo / zhihu / xhs）")
    print(f"  共 {len(posts)} 条，平台分布: {dict((p, len(store.by_platform(p))) for p in store.platforms())}")
    print(f"  话题: {' / '.join(store.topics())}")

    print("\n[2] 情感分析：词典法 + 否定反转 + 程度副词加权")
    for post in posts[:6]:
        result = analyzer.analyze(post.text)
        hits = ",".join(f"{w}({v:+.2f})" for w, v in result.matches[:3])
        print(f"  {post.post_id} [{post.platform}] {result.label:<8} {result.score:+.4f} 命中: {hits}")
    negation = analyzer.analyze("这个产品不好")
    degree = analyzer.analyze("这个产品非常好")
    print(f"  否定反转验证: 「这个产品不好」-> {negation.label} {negation.score:+.4f}")
    print(f"  程度副词验证: 「这个产品非常好」-> {degree.label} {degree.score:+.4f}")

    print("\n[3] 按话题聚合 + 平台互动量归一化")
    tracker = TopicTracker(analyzer, normalizer)
    summaries = tracker.summarize(posts)
    print("  话题            帖子  正/中/负      负面占比  平均情感    热度")
    for item in summaries:
        print(
            f"  {item.topic:<12} {item.total_posts:>3}  "
            f"{item.positive}/{item.neutral}/{item.negative:<3}     "
            f"{item.negative_ratio:>5.0%}   {item.avg_sentiment:+.4f}  {item.heat:>7.2f}"
        )

    print("\n[4] 负面情绪趋势检测（窗口 3 天）")
    trend_tool = SentimentTrend(analyzer, window=3)
    trend_map = {}
    for topic in store.topics():
        trend = trend_tool.analyze(store.by_topic(topic))
        trend_map[topic] = trend
        print(
            f"  {topic:<12} 前3天 {trend['early_negative_ratio']:>5.0%} -> "
            f"后3天 {trend['recent_negative_ratio']:>5.0%} | "
            f"变化 {trend['delta']:+.0%} | 斜率 {trend['slope']:+.3f} | 上升 {trend['rising']}"
        )

    print("\n[5] 输出舆情全景报告")
    report = AggregationReport().build(posts, summaries, trend_map, analyzer, normalizer)
    print(AggregationReport().render(report))


def score_demo() -> None:
    analyzer = SentimentAnalyzer()
    for text in ["非常好", "不好", "非常糟糕", "不算惊喜", "体验一般"]:
        result = analyzer.analyze(text)
        print(f"  {text:<10} -> {result.label:<8} {result.score:+.4f} {result.matches}")


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "demo"
    if cmd == "demo":
        demo()
    elif cmd == "score":
        score_demo()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
