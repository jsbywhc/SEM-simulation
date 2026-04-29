本地运行方式:
1. 双击项目根目录的 start_sem_simulator.cmd
2. 脚本会启动本地 HTTP 服务，并自动打开 SEM_simulator.html
3. 关闭时在启动窗口按 Ctrl+C，然后关闭窗口

可选命令:
在项目根目录执行:
powershell -ExecutionPolicy Bypass -File .\serve_sem_local.ps1

指定端口:
powershell -ExecutionPolicy Bypass -File .\serve_sem_local.ps1 -Port 8080

只启动服务，不自动打开浏览器:
powershell -ExecutionPolicy Bypass -File .\serve_sem_local.ps1 -NoBrowser
