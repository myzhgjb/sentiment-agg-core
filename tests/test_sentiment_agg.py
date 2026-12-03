"""sentiment-agg-core 单元测试：存储 / 情感 / 归一化 / 话题 / 趋势 / 报告。

运行：python -m unittest discover -s tests -v
"""

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.models import Post  # noqa: E402
from src.normalizer import PlatformNormalizer  # noqa: E402
from src.report import AggregationReport  # noqa: E402
from src.sentiment import SentimentAnalyzer  # noqa: E402
from src.store import PostStore  # noqa: E402
from src.topics import TopicTracker  # noqa: E402
from src.trend import SentimentTrend, linear_slope  # noqa: E402

BASE = datetime(2026, 6, 1, 9, 0)


def make_store() -> PostStore:
    store = PostStore()
    rows = [
        ("weibo", "话题A", "产品非常好，我很喜欢", 1, 100, 20, 5),
        ("zhihu", "话题A", "这次升级并不算好", 2, 200, 40, 10),
        ("xhs", "话题A", "有点失望，体验很差", 3, 50, 10, 2),
        ("weibo", "话题B", "非常糟糕，客服冷漠", 4, 300, 60, 15),
        ("xhs", "话题B", "外观漂亮，值得推荐", 5, 80, 12, 3),
    ]
    for i, (platform, topic, text, day, likes, comments, shares) in enumerate(rows):
        store.add(
            platform=platform,
            topic=topic,
            text=text,
            ts=BASE + timedelta(days=day - 1),
            likes=likes,
            comments=comments,
            shares=shares,
        )
    return store


class TestPostStore(unittest.TestCase):
    def test_add_and_auto_id(self):
        store = make_store()
        self.assertEqual(len(store), 5)
        self.assertEqual([p.post_id for p in store.all()], [f"p{i:04d}" for i in range(1, 6)])

    def test_filter_by_platform_and_topic(self):
        store = make_store()
        self.assertEqual(len(store.by_platform("weibo")), 2)
        self.assertEqual(len(store.by_topic("话题A")), 3)
        self.assertEqual(store.platforms(), ["weibo", "xhs", "zhihu"])

    def test_range_and_top(self):
        store = make_store()
        in_range = store.in_range(BASE, BASE + timedelta(days=2))
        self.assertEqual(len(in_range), 3)
        top = store.top_by_engagement(1)[0]
        self.assertEqual(top.platform, "weibo")
        self.assertEqual(top.raw_engagement, 375)

    def test_reject_unknown_platform(self):
        with self.assertRaises(ValueError):
            PostStore().add("twitter", "话题C", "hello", BASE)


class TestSentimentAnalyzer(unittest.TestCase):
    def setUp(self):
        self.analyzer = SentimentAnalyzer()

    def test_positive(self):
        result = self.analyzer.analyze("这个产品非常好，我很喜欢")
        self.assertEqual(result.label, "positive")
        self.assertGreater(result.score, 0.3)

    def test_negative(self):
        result = self.analyzer.analyze("体验非常糟糕，非常失望")
        self.assertEqual(result.label, "negative")
        self.assertLess(result.score, -0.4)

    def test_negation_reversal(self):
        positive = self.analyzer.analyze("这个产品好")
        negative = self.analyzer.analyze("这个产品不好")
        self.assertEqual(positive.label, "positive")
        self.assertEqual(negative.label, "negative")
        self.assertLess(negative.score, 0)

    def test_degree_adverb(self):
        weak = self.analyzer.analyze("这个产品好")
        strong = self.analyzer.analyze("这个产品非常好")
        self.assertGreater(strong.score, weak.score)

    def test_neutral(self):
        result = self.analyzer.analyze("今天天气不错")
        self.assertEqual(result.label, "neutral")
        self.assertEqual(result.matches, [])

    def test_extra_lexicon(self):
        analyzer = SentimentAnalyzer(extra_lexicon={"顶呱呱": 2.0})
        self.assertEqual(analyzer.analyze("表现顶呱呱").label, "positive")


class TestPlatformNormalizer(unittest.TestCase):
    def setUp(self):
        self.normalizer = PlatformNormalizer()
        self.store = make_store()

    def test_platform_weights_change_score(self):
        post = Post("x", "weibo", "A", "text", BASE, 100, 10, 5)
        zhihu = Post("y", "zhihu", "A", "text", BASE, 100, 10, 5)
        self.assertGreater(self.normalizer.normalize(zhihu), self.normalizer.normalize(post))

    def test_monotonic_and_capped(self):
        small = Post("x", "weibo", "A", "text", BASE, 10, 1, 0)
        large = Post("y", "weibo", "A", "text", BASE, 10000, 1000, 500)
        self.assertGreater(self.normalizer.normalize(large), self.normalizer.normalize(small))
        self.assertLessEqual(self.normalizer.normalize(large), 100.0)

    def test_rank_descending(self):
        ranked = self.normalizer.rank(self.store.all())
        scores = [score for _, score in ranked]
        self.assertEqual(scores, sorted(scores, reverse=True))


class TestTopicTracker(unittest.TestCase):
    def test_distribution(self):
        summaries = TopicTracker().summarize(make_store().all())
        topic_a = next(s for s in summaries if s.topic == "话题A")
        self.assertEqual(topic_a.total_posts, 3)
        self.assertEqual(topic_a.positive + topic_a.neutral + topic_a.negative, 3)
        self.assertAlmostEqual(topic_a.negative_ratio + topic_a.positive_ratio, 1.0, places=4)

    def test_heat_order_and_top_posts(self):
        summaries = TopicTracker().summarize(make_store().all())
        heats = [s.heat for s in summaries]
        self.assertEqual(heats, sorted(heats, reverse=True))
        self.assertLessEqual(len(summaries[0].top_posts), 3)


class TestSentimentTrend(unittest.TestCase):
    def test_linear_slope(self):
        self.assertGreater(linear_slope([1.0, 2.0, 3.0, 4.0]), 0)
        self.assertAlmostEqual(linear_slope([2.0, 2.0, 2.0]), 0.0)

    def test_detect_negative_rise(self):
        store = PostStore()
        for day in range(1, 7):
            text = "非常好，我很喜欢，推荐" if day <= 3 else "非常糟糕，非常失望，投诉"
            store.add("weibo", "话题A", text, BASE + timedelta(days=day - 1))
        trend = SentimentTrend(window=3).analyze(store.all())
        self.assertTrue(trend["rising"])
        self.assertAlmostEqual(trend["delta"], 1.0, places=4)
        self.assertGreater(trend["slope"], 0)

    def test_stable_no_false_alarm(self):
        store = PostStore()
        for day in range(1, 7):
            store.add("weibo", "话题A", "非常好，我很喜欢", BASE + timedelta(days=day - 1))
        trend = SentimentTrend(window=3).analyze(store.all())
        self.assertFalse(trend["rising"])

    def test_insufficient_data(self):
        store = make_store()
        trend = SentimentTrend(window=3).analyze(store.all())
        self.assertFalse(trend["rising"])
        self.assertIn("不足", trend["message"])


class TestAggregationReport(unittest.TestCase):
    def test_build_and_render(self):
        store = make_store()
        analyzer = SentimentAnalyzer()
        normalizer = PlatformNormalizer()
        summaries = TopicTracker(analyzer, normalizer).summarize(store.all())
        trend_map = {t: SentimentTrend(analyzer, 3).analyze(store.by_topic(t)) for t in store.topics()}
        report = AggregationReport().build(store.all(), summaries, trend_map, analyzer, normalizer)
        text = AggregationReport().render(report)
        self.assertEqual(report["overview"]["total_posts"], 5)
        self.assertEqual(len(report["chart_data"]), 2)
        self.assertIn("舆情全景报告", text)
        self.assertIn("风险预警", text)

    def test_empty_store(self):
        report = AggregationReport().build([], [], {}, SentimentAnalyzer(), PlatformNormalizer())
        self.assertEqual(report["overview"]["total_posts"], 0)
        self.assertIn("无帖子数据", report["warnings"])


if __name__ == "__main__":
    unittest.main()
