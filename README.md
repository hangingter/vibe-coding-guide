# Vibe Coding 从零开始

Gavin Cao 的中文跟做课。从开发工具和网页上线学起，逐步设计和实现视频生成 Agent，再扩展到 ESP32、安卓与微信小程序。

[打开课程](https://hangingter.github.io/vibe-coding-guide/) · [分镜卡练习](https://hangingter.github.io/vibe-coding-guide/examples/shot-card.html)

## 本地预览

教程网站使用原生 HTML、CSS 和 JavaScript。进入项目目录后运行：

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

打开 [本地预览](http://127.0.0.1:8000/)。

- `index.html` 包含七章课程。
- `assets/` 包含漫画、样式、进度和队列演示。
- `examples/shot-card.html` 是第二章的单文件练习，可下载并另存为 `index.html`。

课程进度保存在当前浏览器。第三章的队列演示在浏览器中模拟运行。第五章讲解实际视频生成服务的实现和部署流程。

## 发布

GitHub Pages 从 `main` 分支根目录发布。推送后可在 Actions 查看部署状态。[GitHub Pages 官方文档](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
