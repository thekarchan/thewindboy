# Glean 发布规则

沿用原有选题标准、时区和定时任务。在 `thekarchan/thewindboy` 的 `source` 分支提交 `data/readinghub/YYYY-MM-DD.json`。保留现有 JSON 字段。每天用 UTC+08:00，使用唯一且稳定的 `slug`，把作者或出版社的原文放在 `links[0]`，其余链接可放讨论或补充资料。更新当天文件前先读取远端内容，按 slug 和原文 URL 去重，保留当天已发布的条目。

只有公版、有转载及翻译许可，或已获得明确授权的文章，才添加可选的 `body` 对象。它包含以下字段。

| 字段 | 内容 |
| --- | --- |
| `language` | 原文语言标签，例如 `en`、`zh` 或 `ja` |
| `rights` | 给读者看的转载依据，例如「公版」或具体的 Creative Commons 许可名称 |
| `rights_url` | 可核实权利状态或授权条件的 HTTPS 链接 |
| `blocks` | 按原文顺序排列。每项的 `original` 为一段正文、标题、列表或代码，以 Markdown 表达。英文原文加 `zh`。中文原文只保留 `original`。其他语言同时保留 `original`、`zh` 和 `en`。 |

从首段到结尾逐段翻译，保留章节、小标题、注释、链接、列表与代码。每个原文段落和对应译文放在同一个区块。正文从二级标题开始，不包含原始 HTML 和 Hugo shortcode。原站图片仅在图片许可也明确时用 HTTPS Markdown 图片链接。文章无法完整取得、权利不明或遇到付费墙时，保留摘要、阅读线索和原文链接，省略 `body`。

提交前运行 `python3 scripts/check-readinghub.py`。沿用原有 Git 推送及网站构建流程，发布后检查列表标题能打开 `/reading/<slug>/`，原文能在新标签页打开。Glean 不进入博客 RSS。
