# SEM Simulation Local

扫描电子显微镜（SEM）交互模拟器，适用于教学演示、科普活动和本地展台。

本项目为纯静态站点，运行和部署均不需要数据库或后端服务。

## 功能

- 中文界面与操作提示
- SEM 标准操作流程引导
- 加速电压、束斑尺寸、工作距离、亮度、对比度、放大倍率、聚焦和像散校正
- SE / BSE 成像切换
- 快速扫描与慢速扫描
- 自由探索模式
- 键盘快捷键与实体控制器适配
- 显微图像保存

## 快速开始

运行环境：Python 3.7 或更高版本。

### Windows

双击：

```text
start_local.bat
```

或在项目目录执行：

```powershell
python run_local.py
```

### macOS / Linux

```bash
python3 run_local.py
```

也可以使用启动脚本：

```bash
sh start_local.sh
```

启动后浏览器会自动访问：

```text
http://127.0.0.1:8000/
```

按 `Ctrl+C` 停止服务。

### 启动参数

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `--host` | 监听地址；局域网访问时使用 `0.0.0.0` | `127.0.0.1` |
| `--port` | HTTP 端口 | `8000` |
| `--no-browser` | 启动后不自动打开浏览器 | 关闭 |
| `--strict-port` | 端口占用时直接退出 | 关闭 |

示例：

```bash
# 使用 8080 端口
python run_local.py --port 8080

# 开放局域网访问
python run_local.py --host 0.0.0.0 --port 8000 --no-browser
```

未启用 `--strict-port` 时，如果指定端口被占用，脚本会自动尝试后续 10 个端口。

## 主要文件

```text
SEM-simulation/
├── index.html          # 网站入口
├── css/                # 页面样式
├── js/                 # 模拟器逻辑
├── images/             # 界面与样品资源
├── run_local.py        # 本地 HTTP 服务
├── start_local.bat     # Windows 启动脚本
├── start_local.sh      # macOS / Linux 启动脚本
├── esa.jsonc           # 阿里云 ESA Pages 配置
├── LICENSE
└── README.md
```

## 部署

部署时至少需要以下内容：

```text
index.html
css/
js/
images/
LICENSE
```

所有文件和目录应保持原有相对路径。

### Linux 服务器（Nginx）

将站点文件上传到服务器：

```bash
sudo mkdir -p /var/www/sem-simulation
sudo cp -R index.html css js images LICENSE /var/www/sem-simulation/
```

Nginx 配置示例：

```nginx
server {
    listen 80;
    listen [::]:80;
    server_name sem.example.com;

    root /var/www/sem-simulation;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

检查并重载配置：

```bash
sudo nginx -t
sudo systemctl reload nginx
```

完成 DNS 解析后，使用 Certbot 或云厂商证书服务配置 HTTPS。

### 宝塔面板

1. 进入 **网站**，选择 **添加站点**。
2. 填写域名和站点根目录。
3. PHP 版本选择 **纯静态**，数据库选择 **不创建**。
4. 将 `index.html`、`css/`、`js/`、`images/` 和 `LICENSE` 上传到站点根目录。
5. 在 **默认文档** 中确认 `index.html` 位于首位。
6. 在 **SSL** 中申请证书并启用 HTTPS。
7. 访问域名并检查浏览器控制台是否存在资源加载错误。

本项目不需要伪静态规则、反向代理或进程守护。

### Cloudflare Pages

#### Git 仓库部署

1. 将项目推送至 GitHub 或 GitLab。
2. 在 Cloudflare 控制台进入 **Workers & Pages**。
3. 创建 Pages 项目并连接仓库。
4. 设置构建参数：

| 配置项 | 值 |
| --- | --- |
| Framework preset | `None` |
| Root directory | 留空 |
| Build command | `rm -rf dist && mkdir -p dist && cp -R index.html LICENSE css js images dist/` |
| Build output directory | `dist` |

5. 开始部署。
6. 部署完成后使用 `*.pages.dev` 地址访问，或在 **Custom domains** 中绑定自定义域名。

#### Direct Upload

创建 Direct Upload 项目后，将以下内容放在同一目录并上传：

```text
index.html
css/
js/
images/
LICENSE
```

Cloudflare Pages 文档：

- [Static HTML](https://developers.cloudflare.com/pages/framework-guides/deploy-anything/)
- [Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/)

### 阿里云 Serverless（ESA Pages）

仓库已包含 `esa.jsonc`：

```json
{
  "name": "sem-simulation",
  "installCommand": "",
  "buildCommand": "rm -rf dist && mkdir -p dist && cp -R index.html LICENSE css js images dist/",
  "assets": {
    "directory": "./dist"
  }
}
```

部署步骤：

1. 将项目推送至 GitHub。
2. 在阿里云 ESA 控制台进入 **边缘计算和 AI → 函数和 Pages**。
3. 创建 Pages 项目并选择 **导入 GitHub 仓库**。
4. 选择仓库和生产分支。
5. 确认项目读取 `esa.jsonc`，然后开始部署。
6. 部署完成后使用测试地址验证。
7. 在项目设置中绑定自定义域名。

阿里云 ESA Pages 文档：

- [通过 GitHub 仓库创建 Pages](https://help.aliyun.com/zh/edge-security-acceleration/esa/user-guide/connect-pages-to-github)
- [Pages 构建配置与路由](https://help.aliyun.com/zh/edge-security-acceleration/esa/user-guide/build-pages)

## 快捷键

### 按钮与模式

| 按键 | 功能 |
| --- | --- |
| A | 高压 HT 开关 |
| S | SE / BSE 切换 |
| D | 进气 |
| F | 打开样品仓 |
| G | 抽真空 |
| 1 / 2 / 3 / 4 | 选择样品 |
| 5 | 快速扫描 |
| 6 | 慢扫 1 |
| 7 | 慢扫 2 |

### 参数调节

| 按键 | 功能 |
| --- | --- |
| Q / W | 加速电压减小 / 增大 |
| E / R | 束斑尺寸减小 / 增大 |
| T / Y | 工作距离减小 / 增大 |
| U / I | 亮度减小 / 增大 |
| O / P | 对比度减小 / 增大 |
| J / K | 放大倍率减小 / 增大 |
| Z / X | 粗聚焦减小 / 增大 |
| C / V | 细聚焦减小 / 增大 |
| B / N | X 像散校正减小 / 增大 |
| M / L | Y 像散校正减小 / 增大 |

## 署名与许可

原始 SEM 模拟器由 Andres Vasquez 为 Microscopy Australia 制作：

- <https://myscope.training/SEM_simulator.html>
- <https://www.andresvasquez.net>

原作品采用 [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) 许可。

本地改编由 jsbywhc 和 flareflaw 完成。详细许可与署名信息见 [LICENSE](LICENSE)。
