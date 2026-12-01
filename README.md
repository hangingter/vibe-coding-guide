# Vibe Coding 从零开始

Gavin Cao 的中文视频 Agent 系统工程课程。12 周正式讲义与实验，另有七模块导览和零基础漫画。

[课程首页](https://hangingter.github.io/vibe-coding-guide/) · [课程大纲](https://hangingter.github.io/vibe-coding-guide/curriculum/00-syllabus.html) · [雨巷片场实训](curriculum/practicum.md) · [实验包](https://hangingter.github.io/vibe-coding-guide/curriculum/labs.html) · [毕业项目](https://hangingter.github.io/vibe-coding-guide/curriculum/capstone.html)

## 本地使用

网站直接发布静态 HTML，无需构建工具即可预览。

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

在浏览器打开 [本地预览](http://127.0.0.1:8000/)。`index.html` 是课程导览，`curriculum/` 保存课程源稿与生成的 HTML，`labs/` 保存本地实验基线，`practicum/` 是学员跟做用的雨巷片场工程。

## 更新课程与实验

修改 Markdown 或 Python 基线后，重新生成 HTML 与实验 ZIP，再将源文件和生成物一起提交。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r tools/requirements-course.txt
.venv/bin/python tools/build_course.py
(cd labs && python3 -B -m unittest -v)
(cd practicum && python3 -B -m unittest discover -s tests -v)
```

GitHub Pages 从 `main` 分支根目录发布。推送后可在 Actions 查看部署状态。
