"""帖子存储层：内存中的多平台帖子仓库，提供筛选与排序能力。"""

from __future__ import annotations

from datetime import datetime

from .models import Post

SUPPORTED_PLATFORMS = ("weibo", "zhihu", "xhs")


class PostStore:
    """模拟采集落库后的帖子集合（纯内存，便于复现与测试）。"""

    def __init__(self) -> None:
        self._posts: list[Post] = []
        self._seq = 0

    def add(
        self,
        platform: str,
        topic: str,
        text: str,
        ts: datetime,
        likes: int = 0,
        comments: int = 0,
        shares: int = 0,
        author: str = "匿名",
        post_id: str | None = None,
    ) -> Post:
        """新增一条帖子；未给 ID 时按 p0001 递增生成。"""
        if platform not in SUPPORTED_PLATFORMS:
            raise ValueError(f"不支持的平台: {platform}，可选 {SUPPORTED_PLATFORMS}")
        self._seq += 1
        post = Post(
            post_id=post_id or f"p{self._seq:04d}",
            platform=platform,
            topic=topic,
            text=text,
            ts=ts,
            likes=likes,
            comments=comments,
            shares=shares,
            author=author,
        )
        self._posts.append(post)
        return post

    def add_many(self, posts: list[dict]) -> list[Post]:
        """批量灌入，字典字段与 add() 同名。"""
        return [self.add(**item) for item in posts]

    def all(self) -> list[Post]:
        """按发布时间升序返回全部帖子。"""
        return sorted(self._posts, key=lambda p: p.ts)

    def by_platform(self, platform: str) -> list[Post]:
        return [p for p in self.all() if p.platform == platform]

    def by_topic(self, topic: str) -> list[Post]:
        return [p for p in self.all() if p.topic == topic]

    def in_range(self, start: datetime, end: datetime) -> list[Post]:
        """闭区间筛选，便于按时间窗口切片。"""
        return [p for p in self.all() if start <= p.ts <= end]

    def platforms(self) -> list[str]:
        return sorted({p.platform for p in self._posts})

    def topics(self) -> list[str]:
        return sorted({p.topic for p in self._posts})

    def top_by_engagement(self, n: int = 5) -> list[Post]:
        """按原始互动量降序取热门帖。"""
        return sorted(self._posts, key=lambda p: p.raw_engagement, reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._posts)
