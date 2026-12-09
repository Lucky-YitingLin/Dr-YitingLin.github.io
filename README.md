# Yiting Lin’s Homepage

Demo、

Version 86.13.00

## 更新论文

每篇论文在 `_publications/` 中只维护一份 Markdown 记录。`date` 填在线发表日期，用于排序和划分年份。`doi` 填裸 DOI，`category` 填 `manuscripts`、`conferences` 或 `books`。卷期年份与在线发表年份不同时，引用保留正式卷期年份，也可用 `publication_year` 指定详情页的展示年份。

`full_citation` 填写包含全体作者的完整引用，没有单独设置时用 `citation`。`code_url` 填该论文对应的 GitHub 代码仓库。`invited`、`esi_hot` 和 `esi_highly_cited` 可分别设为 `true` 添加标记。

GitHub Pages 构建时会更新中英文 Publications 和首页 NEWS，编号按收录总数倒序生成。Publications 按在线发表年份分组，跨年连续编号。

两个首页的代表作按 `_data/homepage.yml` 中的 DOI 清单选取，ESI 总数也在该文件修改。引用数和 H 指数由现有 Google Scholar 工作流更新。
