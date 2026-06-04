---
name: document-format-conversion
description: 通用文档格式规范与转换流程。适用于编写或整理 Markdown 文档、约束标题/目录/公式/表格/图片路径格式、使用本 skill 自带 scripts/md2html.py 或同类脚本导出 HTML，以及排查 HTML 转换后的目录、公式、图片和表格显示问题。
---

# 文档格式与转换

## 适用场景

当用户要求编写、整理、迁移或导出 Markdown 文档，并且需要稳定转换为 HTML 时，使用本 skill。重点关注：

- Markdown 源文件结构是否适合自动转换。
- 标题、目录、公式、表格、图片路径是否稳定。
- HTML 是否有可点击目录、可渲染公式和可加载图片。
- 转换脚本是否可能因 Markdown 结构异常卡住。

## 转换入口

本 skill 自带转换脚本，开源迁移时拷贝整个 `document-format-conversion/` 目录即可。优先从 skill 目录调用：

```bash
python skills/document-format-conversion/scripts/md2html.py <markdown-path>.md
```

指定输出路径时：

```bash
python skills/document-format-conversion/scripts/md2html.py <markdown-path>.md -o <output-path>.html
```

如果项目根目录额外提供 `md2html.py`，它可以只是转发到本 skill 脚本的兼容 wrapper，不要让 skill 依赖根目录脚本。若在其他项目中没有该路径，先查找同类转换脚本或项目文档；不要臆造命令。若要新增转换脚本，应默认支持：

- fenced math code block 转 MathJax display math。
- 标题自动生成 `id`。
- 自动生成可点击目录，最好是侧边栏目录。
- 图片路径按输出 HTML 所在目录重写为相对路径。
- 对异常 Markdown 块有兜底消费逻辑，避免死循环。

## Markdown 格式要求

标题必须使用标准 Markdown 标题。目录和锚点依赖标题生成：

```markdown
# 文档标题
## 1. 一级章节
### 1.1 二级章节
```

不要把标题写成加粗普通段落，例如：

```markdown
**1. 一级章节**
```

目录不需要手工维护。若源文件开头已有形如下面的手写目录，可以保留，但转换器应在 HTML 中自动隐藏或避免重复展示：

```markdown
- [文档标题](#文档标题)
  - [1. 一级章节](#1-一级章节)
```

## 公式

公式优先使用 fenced code block：

````markdown
```math
\frac{dx}{dt}=f(x,u,d)
```
````

也可以使用 `latex` 或 `tex` 作为代码块语言：

````markdown
```latex
y_k=C_kx_k+D_ku_k
```
````

避免混用未闭合的 `$`、`$$` 或把多行公式直接放进普通段落。转换器应保持公式内容给 MathJax 处理，不要对公式内部做 Markdown 行内替换。

## 表格

表格使用标准 Markdown 表格：

```markdown
| 符号 | 含义 | 说明 |
|---|---|---|
| `x_k` | 当前状态 | 第 k 个控制周期的状态 |
```

表格中的变量符号尽量用反引号。不要在表格单元格里直接写 HTML 下标，例如：

```markdown
| x<sub>k&#124;k-1</sub> | 当前预测状态 |
```

很多简易转换器会转义 HTML，导致页面显示出 `x<sub>...` 乱码。表达 Kalman/EKF 常见的 `k|k-1` 条件下标时，在表格里使用斜杠写法：

```markdown
| `x_{k/k-1}` | 当前预测状态 |
| `P_{k/k-1}` | 当前预测协方差 |
```

## 图片资产

图片应放在 Markdown 所在目录的 `assets/` 子目录下：

```text
<doc-dir>/assets/
```

Markdown 中使用相对当前文档的路径：

```markdown
![图说明](assets/example.png)
```

不要让最终交付文档直接引用临时产物目录，例如 `../runs/...`、`/tmp/...` 或用户机器上的绝对路径。若图片先由脚本生成到临时目录，交付前移动到文档目录的 `assets/` 下，再修正 Markdown 路径。

## HTML 验证

生成 HTML 后至少检查转换命令和脚本语法：

```bash
python skills/document-format-conversion/scripts/md2html.py <markdown-path>.md
python -m py_compile skills/document-format-conversion/scripts/md2html.py
```

检查图片引用是否都能解析到实际文件：

```bash
python - <<'PY'
from pathlib import Path
import re

for rel in ["<markdown-path>.md", "<output-path>.html"]:
    p = Path(rel)
    text = p.read_text(encoding="utf-8")
    if p.suffix == ".md":
        refs = re.findall(r'!\[[^\]]*\]\(([^)]+)\)', text)
    else:
        refs = re.findall(r'<img\s+src="([^"]+)"', text)
    print(rel)
    for ref in refs:
        target = (p.parent / ref).resolve()
        print(" ", ref, "OK" if target.exists() else "MISSING")
PY
```

检查目录链接是否都有对应标题锚点：

```bash
python - <<'PY'
from pathlib import Path
import re

html = Path("<output-path>.html").read_text(encoding="utf-8")
ids = set(re.findall(r'<h[1-6]\s+id="([^"]+)"', html))
hrefs = re.findall(r'class="toc-link[^"]*"\s+href="#([^"]+)"', html)
print("heading_ids", len(ids))
print("toc_hrefs", len(hrefs))
print("missing", [href for href in hrefs if href not in ids])
PY
```

## 排查转换卡住

如果转换命令长时间无输出，优先怀疑转换器的 Markdown 块解析没有推进当前行号。常见触发点：

- 缩进无序列表，例如 `  - item`。
- 缩进编号列表，例如 `  1. item`。
- 被识别为块开头，但没有任何分支消费的行。
- 未闭合代码块或公式块。

修脚本时要确保每个分支都能递增行号，或者有兜底把当前行作为普通段落消费，避免死循环。
