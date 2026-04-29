# MyScope 爬取脚本

这个仓库现在提供一个最小可执行爬虫，用来从 `https://myscope.training/SEM_simulator.html` 出发，抓取入口页及其同域静态资源，并把结果保存到本地目录。

## 用法

本地模拟器一键启动:

```powershell
.\start_sem_simulator.cmd
```

它会启动本地 HTTP 服务，并自动打开:

```text
http://127.0.0.1:8000/SEM_simulator.html
```

如果 8000 端口已被占用，脚本会自动尝试下一个可用端口。

手动指定端口:

```powershell
powershell -ExecutionPolicy Bypass -File .\serve_sem_local.ps1 -Port 8080
```

只启动服务，不自动打开浏览器:

```powershell
powershell -ExecutionPolicy Bypass -File .\serve_sem_local.ps1 -NoBrowser
```

停止服务: 在启动窗口按 `Ctrl+C`。

## 爬取脚本

```powershell
python .\scrape_site.py
```

常见参数：

```powershell
python .\scrape_site.py `
  --output-dir .\scraped_site `
  --max-pages 1 `
  --max-files 300 `
  --delay 0.3
```

如果你确实要沿着页面里的同域链接继续抓更多 HTML 页面：

```powershell
python .\scrape_site.py --follow-pages --max-pages 100 --max-files 1000
```

如果确认目标站点允许且你需要忽略 `robots.txt`：

```powershell
python .\scrape_site.py --ignore-robots
```

执行完成后：

- 下载内容会保存在 `output-dir` 指定目录下
- 抓取清单会写入 `manifest.json`
- HTML、图片、脚本、样式等资源会按 URL 路径落盘
