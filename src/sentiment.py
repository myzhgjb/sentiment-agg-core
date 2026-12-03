"""词典法中文情感分析。

不依赖 jieba / snownlp 等第三方库，纯字符串扫描实现：
1. 正向/负向情感词词典，命中 longest-match 词条累计权重
2. 前视窗口内出现否定词 -> 情感反转（如「不好」）
3. 前视窗口内出现程度副词 -> 权重加权（如「非常好」）
4. 用 score/(|score|+3) 映射到 [-1, 1]，再按阈值给出标签
"""

from __future__ import annotations

from dataclasses import dataclass

POSITIVE_WORDS: dict[str, float] = {
    "好": 1.0, "喜欢": 1.5, "满意": 1.5, "优秀": 1.5, "赞": 1.2,
    "棒": 1.2, "开心": 1.3, "惊喜": 1.4, "推荐": 1.2, "方便": 1.0,
    "强大": 1.2, "值得": 1.1, "漂亮": 1.2, "稳定": 1.0, "突破": 1.3,
    "领先": 1.3, "称赞": 1.4, "增长": 1.0, "改善": 1.2, "友好": 1.0,
    "高效": 1.2, "清晰": 1.0, "流畅": 1.2, "实惠": 1.1, "靠谱": 1.2,
}

NEGATIVE_WORDS: dict[str, float] = {
    "差": -1.0, "糟糕": -1.6, "失望": -1.5, "垃圾": -1.8, "差评": -1.5,
    "难用": -1.4, "卡顿": -1.3, "崩溃": -1.6, "投诉": -1.3, "慢": -1.0,
    "贵": -1.0, "问题": -1.0, "缺陷": -1.3, "不满": -1.4, "愤怒": -1.6,
    "风险": -1.2, "下降": -1.1, "泄露": -1.6, "欺诈": -1.8, "虚假": -1.5,
    "恶心": -1.6, "后悔": -1.4, "误导": -1.3, "差劲": -1.6, "坑": -1.3,
    "麻烦": -1.1, "冷漠": -1.2, "涨价": -1.0, "延迟": -1.1,
}

NEGATIONS = ("并不", "没有", "不是", "从不", "绝不", "不", "没", "无", "别", "非", "未")
DEGREES: dict[str, float] = {
    "极其": 2.0, "非常": 1.8, "最": 1.9, "特别": 1.7, "太": 1.6,
    "超": 1.6, "很": 1.5, "相当": 1.3, "比较": 1.2, "有点": 0.7,
    "稍微": 0.6, "略": 0.6,
}
LOOKBACK = 4  # 否定词/程度副词的最大回看字符数（需覆盖「非常」这类双字副词）
LEXICON = {**POSITIVE_WORDS, **NEGATIVE_WORDS}
# 长词优先，避免「好」抢先命中「好评」这类更长的词条
MATCH_ORDER = sorted(LEXICON, key=len, reverse=True)  # 默认词典顺序，实例可扩展


@dataclass
class SentimentResult:
    """一条文本的情感分析结果。"""

    score: float                     # [-1, 1]，正为正面
    label: str                       # positive / neutral / negative
    matches: list[tuple[str, float]]  # 命中的情感词及其加权后贡献值

    @property
    def is_negative(self) -> bool:
        return self.label == "negative"


class SentimentAnalyzer:
    """可复用的词典情感分析器；词典可在实例化时扩展。"""

    def __init__(self, extra_lexicon: dict[str, float] | None = None) -> None:
        self.lexicon = dict(LEXICON)
        if extra_lexicon:
            self.lexicon.update(extra_lexicon)
        self._order = sorted(self.lexicon, key=len, reverse=True)

    @staticmethod
    def _modifiers(text: str, start: int) -> tuple[float, bool]:
        """回看 start 前 LOOKBACK 个字符，返回 (程度系数, 是否被否定)。"""
        window = text[max(0, start - LOOKBACK):start]
        degree = 1.0
        hit_degree = ""
        # 程度副词也按长词优先
        for word in sorted(DEGREES, key=len, reverse=True):
            if word in window:
                degree = DEGREES[word]
                hit_degree = word
                break
        # 「非常」里的「非」不能被当成否定词，先把命中的程度副词从窗口剔除
        neg_window = window.replace(hit_degree, " ") if hit_degree else window
        negated = any(word in neg_window for word in NEGATIONS)
        return degree, negated

    def analyze(self, text: str) -> SentimentResult:
        """扫描全文并给出综合情感得分。"""
        total = 0.0
        matches: list[tuple[str, float]] = []
        i = 0
        while i < len(text):
            hit = None
            for word in self._order:
                if text.startswith(word, i):
                    hit = word
                    break
            if hit is None:
                i += 1
                continue
            degree, negated = self._modifiers(text, i)
            weight = self.lexicon[hit] * degree
            if negated:
                weight *= -0.8  # 反转并略衰减，避免「不+极负面」直接翻到极高正面
            total += weight
            matches.append((hit, round(weight, 3)))
            i += len(hit)

        score = total / (abs(total) + 3.0) if total else 0.0
        if score > 0.15:
            label = "positive"
        elif score < -0.15:
            label = "negative"
        else:
            label = "neutral"
        return SentimentResult(round(score, 4), label, matches)

    def analyze_many(self, texts: list[str]) -> list[SentimentResult]:
        return [self.analyze(t) for t in texts]
