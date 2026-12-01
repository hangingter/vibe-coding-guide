"""Render the published course pages and deterministic offline lab download."""
from html import escape
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import markdown
from markdown.extensions.toc import slugify_unicode

ROOT = Path(__file__).resolve().parents[1]
COURSE = ROOT / "curriculum"


def read_page(source):
    title, _, body = source.read_text(encoding="utf-8").partition("\n")
    return title.removeprefix("# "), body


def link(source, label, active):
    current = ' aria-current="page"' if source == active else ""
    return f'<a href="{source.stem}.html"{current}>{escape(label)}</a>'


def write_page(source, weeks, resources):
    title, body = read_page(source)
    nav_links = "\n".join(link(page, read_page(page)[0], source) for page in weeks)
    resource_links = "\n".join(link(page, label, source) for page, label in resources)
    before_after = ""
    if source in weeks:
        index = weeks.index(source)
        previous = link(weeks[index - 1], "上一周", source) if index else link(resources[0][0], "课程大纲", source)
        following = link(weeks[index + 1], "下一周", source) if index + 1 < len(weeks) else link(resources[-1][0], "毕业项目", source)
        before_after = f'<nav class="week-links" aria-label="相邻课程">{previous}{following}</nav>'

    renderer = markdown.Markdown(
        extensions=["fenced_code", "tables", "toc"],
        extension_configs={"toc": {"slugify": slugify_unicode, "toc_depth": "2-3"}},
    )
    content = renderer.convert(body)
    content = content.replace("<table>", '<div class="course-table"><table>')
    content = content.replace("</table>", "</table></div>")
    chapter_contents = ""
    if source in weeks:
        chapter_contents = (f'<details class="chapter-contents"><summary>本课目录</summary>'
                            f'<nav aria-label="本课章节">{renderer.toc}</nav></details>')
    (source.with_suffix(".html")).write_text(f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#f7f8f2">
  <title>{escape(title)} · Vibe Coding</title>
  <link rel="stylesheet" href="../assets/site.css">
  <link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
</head>
<body>
  <a class="skip" href="#main">跳到讲义正文</a>
  <header class="bar"><div class="wrap header-inner">
    <a class="brand" href="../"><span class="mark" aria-hidden="true">✳</span> Vibe Coding <span class="brand-note">从零开始</span></a>
    <nav aria-label="主导航"><a href="00-syllabus.html">课程大纲</a><a href="labs.html">实验包</a><a class="repo" href="capstone.html">毕业项目</a></nav>
  </div></header>
  <div class="wrap curriculum-layout">
    <aside class="course-sidebar">
      <details open>
        <summary>全部课程与资料</summary>
        <nav aria-label="课程周次">
{resource_links}
{nav_links}
        </nav>
      </details>
    </aside>
    <main class="course-article" id="main">
      <p class="eyebrow"><span></span> 视频 Agent 系统工程</p>
      <h1>{escape(title)}</h1>
{chapter_contents}
      {content}
{before_after}
    </main>
  </div>
  <footer class="wrap footer"><span>Vibe Coding 从零开始 · Gavin Cao</span><a href="../#course">返回课程首页</a></footer>
</body>
</html>
""", encoding="utf-8")


def build_labs():
    lab_dir = ROOT / "labs"
    with ZipFile(COURSE / "lab-pack.zip", "w") as archive:
        for source in sorted(lab_dir.iterdir()):
            if source.suffix not in {".py", ".csv"}:
                continue
            entry = ZipInfo(source.name)
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED)


def build_practicum():
    source_dir = ROOT / "practicum"
    allowed = {".py", ".md", ".html", ".css", ".js", ".c", ".h", ".mp4", ".csv"}
    with ZipFile(COURSE / "rainlane-practicum.zip", "w") as archive:
        for source in sorted(source_dir.rglob("*")):
            if not source.is_file() or source.is_symlink():
                continue
            if source.suffix not in allowed and source.name != ".nojekyll":
                continue
            entry = ZipInfo(source.relative_to(source_dir.parent).as_posix())
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED)


def main():
    weeks = sorted(source for source in COURSE.glob("*.md")
                   if re.match(r"(0[1-9]|1[0-2])-", source.name))
    if len(weeks) != 12:
        raise ValueError(f"expected 12 weeks, found {len(weeks)}")
    resources = [(COURSE / name, label) for name, label in (
        ("00-syllabus.md", "课程大纲"), ("orientation.md", "漫画预科"), ("labs.md", "实验包"),
        ("practicum.md", "实训工程"), ("seminar.md", "研讨与论文"),
        ("capstone.md", "毕业项目"))]
    for source in [*weeks, *(page for page, _ in resources)]:
        write_page(source, weeks, resources)
    build_labs()
    build_practicum()


if __name__ == "__main__":
    main()
