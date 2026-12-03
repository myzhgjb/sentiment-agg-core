"""统一帖子数据模型。

借鉴 BettaFish 的多平台采集思想：不同平台字段各异，进入分析管线前先归一成
同一个 Post 结构（平台、话题、文本、时间、互动量），后续模块只依赖这个结构。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime


@dataclass
class Post:
    """一条跨平台帖子。"""

    post_id: str
    platform: str          # weibo / zhihu / xhs
    topic: str             # 归属于哪个话题
    text: str              # 正文
    ts: datetime           # 发布时间
    likes: int = 0         # 点赞数
    comments: int = 0      # 评论数
    shares: int = 0        # 转发/收藏数
    author: str = "匿名"

    @property
    def raw_engagement(self) -> int:
        """原始互动量（未做平台加权）。"""
        return self.likes + self.comments + self.shares

    def to_dict(self) -> dict:
        data = asdict(self)
        data["ts"] = self.ts.strftime("%Y-%m-%d %H:%M")
        return data
