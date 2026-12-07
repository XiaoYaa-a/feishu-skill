# 飞书数据分析 Skills

- [内容运营数据分析](#飞书内容运营数据分析-skill)
- [广告运营数据看板](#飞书广告运营数据看板-skill)

## 飞书内容运营数据分析 Skill

在自己的飞书多维表格里管理小红书和微信公众号的数据。按作品看每日表现，按账号看周月汇总，并把每周复盘整理成可直接查看的数据表和按统计日期归档的周会讲稿。

### 安装

1. [下载并解压 Skill](https://github.com/XiaoYaa-a/feishu-skill/raw/refs/heads/main/feishu-content-analytics.zip)。
2. 将解压得到的 `feishu-content-analytics` 文件夹放入 `~/.agents/skills/`，或放在当前项目的 `.agents/skills/` 目录。
3. 在 Codex 输入 `$feishu-content-analytics`，附上你自己的飞书多维表格链接和任务说明。

### 可以这样用

- 「在这个飞书多维表格里搭建小红书和公众号的日表、周表、月表和数据看板。」
- 「用已授权的统计来源补齐上一周的数据，检查正式日明细和汇总是否一致。」
- 「每周一早上复盘上一完整自然周，把表现差异和下周验证计划写入「周度数据复盘」，并在「周会讲稿」文档里按统计日期保留每期完整讲稿。」

读取平台数据和写入飞书表格使用安装者自己的账号及授权。压缩包包含通用配置、操作说明和复盘流程。

[查看 Skill 入口](feishu-content-analytics/SKILL.md) · [周报与复盘流程](feishu-content-analytics/references/weekly-review.md)

## 飞书广告运营数据看板 Skill

用自己的飞书多维表格建立广告运营日表、周表、月表和看板。默认提供台湾和美国视图，可以换成自己的市场。三个平台分别使用 Meta、苹果后台和 AppsFlyer 的原始数据。

### 安装

在 Codex 中发送下面的指令。

```text
$skill-installer 从 https://github.com/XiaoYaa-a/feishu-skill 安装 skills/feishu-ads-analytics
```

安装后开启新对话，输入以下示例。链接换成你有权限的飞书 Base。

```text
用 $feishu-ads-analytics 搭建我的飞书广告数据看板。台湾和美国分开。
我只填日表，周表、月表和数据看板自动汇总。目标是我的飞书 Base 链接。
```

也可以下载仓库，将完整的 `skills/feishu-ads-analytics` 文件夹放入支持 Agent Skills 的环境的技能目录。建表脚本需要 Python 3.9+、飞书 CLI，以及个人账号对目标 Base 的操作权限。 [飞书 CLI 官方仓库](https://github.com/larksuite/cli)

### 预览和运行

```sh
python3 skills/feishu-ads-analytics/scripts/feishu_ads.py plan
```

预览会生成表结构、公式、视图和图表定义。详细操作见 [建表与看板](skills/feishu-ads-analytics/references/base.md) 和 [数据口径与同步](skills/feishu-ads-analytics/references/sync.md)。

数据同步使用你自己的广告后台和飞书授权。仓库提供空白模板和格式示例。日度、周度、月度看板会读取对应的数据表；日期筛选器和统一图例颜色可在飞书界面设置。

### 许可

本项目采用 [MIT 许可](skills/feishu-ads-analytics/LICENSE)。
