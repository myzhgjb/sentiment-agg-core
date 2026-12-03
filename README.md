# sentiment-agg-core — 多平台舆情情感聚合（核心功能精简实现）

> 用 Python 标准库实现一条完整的舆情聚合管线：**多平台帖子归一 → 中文情感分析 → 互动量归一化 → 话题聚合 → 负面趋势预警 → 全景报告**。零第三方依赖，开箱即跑。

本项目属于「GitHub 简历贡献系列」舆情方向的第一篇，思想借鉴真实开源项目 [BettaFish](https://github.com/666ghj/BettaFish) 的多平台情感采集与话题追踪设计：BettaFish 能从微博、知乎、小红书等渠道采集信息并交给多智能体分析，本项目把其中最值得学习的「归一化 + 聚合 + 预警」内核抽出来，做成一个人人能读懂、能运行、能改的完整实现。

## 一、它解决什么问题

| 痛点 | 本项目的解法 |
| --- | --- |
| 各平台字段、互动量口径不同，无法横向比较 | `PostStore` 统一 `Post` 结构；`PlatformNormalizer` 加权 + log 压缩到 0-100 |
| 中文情感分析依赖重型 NLP 库 | `SentimentAnalyzer` 纯词典扫描，支持否定反转与程度副词加权 |
| 只知道「口碑差」，不知道差在哪里 | `TopicTracker` 按话题输出情感分布、热度、平台构成、热门帖 |
| 负面情绪起来得太晚才发现 | `SentimentTrend` 比较前后时间窗口的负面占比并给出斜率预警 |

## 二、核心架构

```
  微博 / 知乎 / 小红书 模拟数据
            │
            ▼
      PostStore（统一 Post 结构）
            │
     ┌──────┴───────┐
     ▼              ▼
SentimentAnalyzer  PlatformNormalizer
（词典 + 否定反转）  （行为权重 × 平台系数 → log 压缩）
     └──────┬───────┘
            ▼
      TopicTracker（话题情感画像 / 热度排序）
            │
      SentimentTrend（日级分桶 / 窗口对比 / 线性斜率）
            │
            ▼
      AggregationReport（总览 / 热门帖 / 平台分布 / 风险预警）
```

关键设计：

- **情感打分映射**：`score = total / (|total| + 3)`，把无界的词典得分压到 `[-1, 1]`，避免长文本因命中词多而必然极端。
- **否定与程度副词**：回看 4 个字符，先识别程度副词（如「非常」「稍微」）并从回看窗口剔除，再检测否定词，避免把「非常」中的「非」误判为否定。
- **平台归一化**：点赞/评论/转发权重随平台不同而不同，再乘平台体量系数，最后用 `log1p` 压缩到 0-100，既保留排序又抑制爆款的长尾效应。
- **趋势预警双重证据**：窗口负面占比差 > 0.15 触发预警，同时输出最小二乘斜率作为趋势方向佐证；数据不足 2 个窗口时明确不判定，避免误报。

## 三、目录结构

```
sentiment-agg/
├── src/
│   ├── __init__.py
│   ├── models.py        # 统一帖子模型 Post
│   ├── store.py         # PostStore 多平台帖子仓库与筛选
│   ├── sentiment.py     # SentimentAnalyzer 词典情感分析
│   ├── normalizer.py    # PlatformNormalizer 平台互动量归一化
│   ├── topics.py        # TopicTracker 话题聚合
│   ├── trend.py         # SentimentTrend 负面趋势检测
│   ├── report.py        # AggregationReport 舆情全景报告
│   └── cli.py           # 命令行演示入口
├── tests/
│   ├── test_sentiment_agg.py   # 21 项单元测试
│   └── make_screenshots.py     # 截图生成脚本
├── screenshots/
│   ├── 01-cli-demo.png
│   └── 02-unit-tests.png
└── README.md
```

## 四、运行过程（本人实测，Windows + Python 3.13）

### 环境要求

仅 Python 3.8+，无需 pip 安装任何包。生成截图时才需要 Pillow（可选）。

### 步骤 1：运行核心演示

```bash
cd sentiment-agg
python -m src.cli demo
```

实际输出见截图 `screenshots/01-cli-demo.png`：

![CLI 演示](screenshots/01-cli-demo.png)

演示依次验证五件事：

1. **灌入模拟帖子**：24 条数据，weibo / zhihu / xhs 各 8 条，覆盖 3 个话题、6 天
2. **情感分析**：`p0001` 命中「强大(+2.16)、喜欢(+2.25)、推荐(+1.80)」，得分 `+0.6743`；「这个产品不好」被正确反转为 `negative -0.2105`
3. **话题聚合**：AI 大模型 10 条帖、负面占比 50%、热度 759.69，位列热度第一
4. **趋势检测**：AI 大模型负面占比由 33% 升至 83%（变化 +50%，斜率 +0.157），触发预警
5. **全景报告**：13 正面 / 0 中性 / 11 负面，热门帖 TOP1 为知乎《数据泄露风险被曝光……》热度 90.25

### 步骤 2：运行单元测试

```bash
python -m unittest discover -s tests -v
```

实际输出见截图 `screenshots/02-unit-tests.png`：

![单元测试](screenshots/02-unit-tests.png)

21 项测试覆盖帖子存储与筛选、情感分析（含否定反转、程度副词、自定义词典）、平台加权与排序、话题分布、趋势检测与误报抑制、报告生成与空数据兜底，全部通过。末尾真实输出：

```
Ran 21 tests in 0.002s

OK
```

### 步骤 3：单独体验情感词典

```bash
python -m src.cli score
```

实测输出：

```
非常好       -> positive +0.3750 [('好', 1.8)]
不好         -> negative -0.2105 [('好', -0.8)]
非常糟糕     -> negative -0.4898 [('糟糕', -2.88)]
不算惊喜     -> negative -0.2718 [('惊喜', -1.12)]
体验一般     -> neutral  +0.0000 []
```

### 步骤 4：重新生成截图（可选）

```bash
pip install pillow
"C:/Users/mayuzhou/.workbuddy/binaries/python/envs/default/Scripts/python.exe" tests/make_screenshots.py
```

脚本会把 `python -m src.cli demo` 与 `python -m unittest discover -s tests -v` 的真实输出渲染成 PNG，中文使用 `C:/Windows/Fonts/msyh.ttc`（微软雅黑）。

## 五、与原版 BettaFish 的差距

这是教学向精简实现，刻意省略了：真实平台 API 采集与登录态、爬虫反爬策略、LLM 驱动的细粒度情感判断、多智能体辩论与反思、持久化数据库与可视化 Web 界面。保留的是最核心的设计思想——**先把异构数据归一化，再做可解释的聚合，最后用时间窗口发现异常**。当前情感词典仅覆盖常见中文评价词，对反讽、长距离否定等复杂语义无能为力，真实生产环境应换成领域词典或模型分类器。

## 六、许可

MIT — 可自由使用、修改、商用。
