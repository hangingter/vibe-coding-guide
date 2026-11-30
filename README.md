# Vibe Coding 从零开始

Gavin Cao 的中文零基础教程。跟着六节课做出个人待办网页，并发布到 GitHub Pages。

[打开课程](https://hangingter.github.io/vibe-coding-guide/) · [待办示例](https://hangingter.github.io/vibe-coding-guide/examples/todo.html)

## 本地预览

项目使用原生 HTML、CSS 和 JavaScript。进入项目目录后运行：

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

打开 [本地预览](http://127.0.0.1:8000/)。

- `index.html` 包含课程内容、首页演示和实战笔记。
- `assets/` 包含网站样式和交互脚本。
- `examples/todo.html` 是完整的待办练习。可单独下载，另存为 `index.html`，用于自己的跟做仓库。

## 发布

仓库的 GitHub Pages 发布源为 `main` 分支的根目录。提交和推送后，可以在 Actions 查看部署状态。首次配置见 [GitHub Pages 官方文档](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)。

课程进度和完整示例的待办存在当前浏览器中。首页演示的待办随刷新重置。
