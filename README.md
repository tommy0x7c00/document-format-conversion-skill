# document-format-conversion-skill

Claude Code skill：将包含 LaTeX 公式的 Markdown 文档转换为带侧边栏目录、MathJax 渲染的 HTML 页面。

## 功能特性

- **LaTeX 公式渲染** — 支持 fenced math code block（`` ```math ``）及 `\[...\]` 块级公式，通过 MathJax 3 在浏览器端渲染
- **自动侧边栏目录** — 根据标题层级（h1-h3）生成可点击的固定侧边栏导航，自动跳过源文件中的手写目录
- **Mermaid 图表** — 识别 `` ```mermaid `` 代码块并调用 Mermaid.js 渲染
- **表格支持** — 标准 Markdown 表格转 HTML，支持对齐方式
- **图片路径重写** — 自动将 `assets/` 相对路径重写为输出 HTML 所在目录的相对路径
- **响应式布局** — 宽屏侧边栏固定，窄屏自动折叠为顶部目录；打印时隐藏目录
- **兜底解析** — 对异常 Markdown 块有兜底消费逻辑，避免转换卡死

## 目录结构

```
document-format-conversion-skill/
├── README.md
└── document-format-conversion/
    ├── SKILL.md          # Skill 定义文件（Claude Code 读取）
    └── scripts/
        └── md2html.py    # Markdown → HTML 转换脚本
```

## 安装

将 `document-format-conversion/` 目录拷贝到项目的 `skills/` 目录下：

```bash
cp -r document-format-conversion-skill/document-format-conversion skills/
```

## 使用方式

### 基本用法

```bash
python skills/document-format-conversion/scripts/md2html.py input.md
# 生成 input.html
```

### 指定输出路径

```bash
python skills/document-format-conversion/scripts/md2html.py input.md -o output.html
```

### 自定义 MathJax CDN

```bash
python skills/document-format-conversion/scripts/md2html.py input.md \
  --mathjax-cdn https://cdn.jsdelivr.net/npm/mathjax@3
```

## Markdown 编写规范

### 标题

使用标准 Markdown 标题，不要用加粗段落替代：

```markdown
# 文档标题
## 1. 一级章节
### 1.1 二级章节
```

### 公式

推荐使用 fenced code block：

````markdown
```math
\frac{dx}{dt}=f(x,u,d)
```
````

也支持 `latex` / `` `tex` `` 作为代码块语言。避免混用未闭合的 `$` / `$$`。

### 表格

```markdown
| 符号 | 含义 | 说明 |
|---|---|---|
| `x_k` | 当前状态 | 第 k 个控制周期的状态 |
```

表格中变量用反引号包裹，避免直接写 HTML 下标标签（会被转义导致乱码）。

### 图片

图片放在文档同级 `assets/` 目录下，使用相对路径引用：

```markdown
![图说明](assets/example.png)
```

不要使用绝对路径或临时目录路径。

## HTML 验证

生成 HTML 后可运行以下检查：

```bash
# 检查脚本语法
python -m py_compile skills/document-format-conversion/scripts/md2html.py

# 检查图片引用是否都能解析到实际文件
python - <<'PY'
from pathlib import Path
import re

p = Path("output.html")
refs = re.findall(r'<img\s+src="([^"]+)"', p.read_text())
for ref in refs:
    target = (p.parent / ref).resolve()
    print(ref, "OK" if target.exists() else "MISSING")
PY
```

## 依赖

- Python 3.9+
- 无第三方 Python 依赖（纯标准库实现）
- HTML 输出依赖外部 CDN：
  - [MathJax 3](https://www.mathjax.org/) — 公式渲染
  - [Mermaid.js](https://mermaid.js.org/) — 图表渲染

## 许可

MIT
