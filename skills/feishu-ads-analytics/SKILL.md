---
name: feishu-ads-analytics
description: Use when building, syncing, or checking a Feishu Base (飞书多维表格) for Meta ads, Apple backend, and AppsFlyer (AF) metrics across markets, with 日表、周表、月表、数据看板 or historical backfill.
license: MIT
---

# 飞书广告运营数据看板

把已获授权的广告数据写入使用者自己的飞书日表。周表、月表和日度、周度、月度看板复用同一日表，按市场展示各平台原始口径。

- 搭建新 Base 或调整表格、视图、图表时，阅读 [建表与看板](references/base.md)。先辨认目标 Base 和现有字段，已有结构优先复用。脚本位于本技能目录下的 `scripts/feishu_ads.py`，`plan` 可离线预览，得到明确目标后再用 `setup --apply`。
- 导入、补历史、核对数据或设置定时同步时，阅读 [数据口径与同步](references/sync.md)。先取得与目标日期、市场和指标吻合的来源值，再用 `sync` 预览差异。一次定时任务内按顺序同步各来源。
- 看板漏线时，按「图表绑定 → 周月公式 → 日表 → 平台网页」定位。日表的空白会汇总为空，明确的 0 会参与计算。

日表按「日期 × 市场」唯一。周采用周一至周日，月采用自然月。周表、月表需要对应的日期和市场行，公式随日表更新。以 `seed` 补建周期行，保持每个周期和市场一行。

安装、订阅、收入与花费各有独立指标。CTR 使用周期总点击量除以周期总展示量。历史整月金额保存在月表的导入字段。导入时按来源保留缺失和零值，逐批核对实际写入。对已有值的差异先报告，按使用者确认的口径处理。

交付用户自己的 Base 链接以及已核实的日期、市场、指标和失败原因。定时更新以实际运行和回读作为验证。
