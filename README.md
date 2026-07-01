# Gmail 邮件转发系统

自动将 Gmail 邮件转发到指定的邮箱地址。适合需要翻墙才能访问 Gmail 的用户，可在国内服务器上运行，实现邮件自动转发。

## 功能特性

- ✅ 自动检查 Gmail 新邮件
- ✅ 无需翻墙即可转发（在国内服务器上运行）
- ✅ 防止重复转发（自动记录已转发邮件）
- ✅ 支持任何 SMTP 邮箱作为转发目标
- ✅ 详细的日志记录
- ✅ 异常自动重连机制
- ✅ 邮件头编码解析（支持中文）

## 快速开始

### 1. 准备 Gmail 账户

#### 步骤 1：启用两步验证
1. 访问 [Google 账户安全设置](https://myaccount.google.com/security)
2. 点击左侧菜单的 **安全**
3. 向下滚动找到 **两步验证**，点击 **启用**

#### 步骤 2：生成应用密码
1. 访问 [Google 账户应用密码](https://myaccount.google.com/apppasswords)
2. 在 **选择应用** 下拉菜单选择 **邮件**
3. 在 **选择设备** 下拉菜单选择 **其他（自定义名称）**，输入 "邮件转发"
4. 点击 **生成**
5. 复制显示的 **16 位密码**（格式：xxxx xxxx xxxx xxxx）

### 2. 配置转发目标

以 **QQ 邮箱**为例：

#### 获取授权码
1. 登录 [QQ 邮箱](https://mail.qq.com)
2. 点击 **设置** → **账户** → **POP3/IMAP/SMTP/Exchange/CardDAV 服务**
3. 启用 **IMAP/SMTP 服务**
4. 点击 **生成授权码**，复制 16 位授权码

**其他邮箱配置参考：**

| 邮箱服务 | SMTP 服务器 | 端口 | 是否需要授权码 |
|---------|-----------|------|-------------|  
| QQ 邮箱 | smtp.qq.com | 465 | 是 |
| 网易邮箱 | smtp.163.com | 465 | 是 |
| Outlook | smtp-mail.outlook.com | 587 | 否（用密码） |
| 腾讯企业邮 | smtp.exmail.qq.com | 465 | 是 |

### 3. 安装依赖

```bash
# 本项目仅使用 Python 标准库，无需安装额外依赖
# 需要 Python 3.6+
python3 --version
```

### 4. 配置文件

复制 `config_example.json` 为 `config.json`：

```bash
cp config_example.json config.json
```

编辑 `config.json`，填入实际的邮箱信息：

```json
{
  "gmail": {
    "email": "your_email@gmail.com",
    "app_password": "xxxx xxxx xxxx xxxx"
  },
  "forward_to": {
    "email": "your_qq@qq.com",
    "smtp_server": "smtp.qq.com",
    "smtp_port": 465,
    "smtp_user": "your_qq@qq.com",
    "smtp_password": "qq_authorization_code"
  },
  "settings": {
    "check_interval_seconds": 300,
    "enable_logging": true
  }
}
```

### 5. 直接修改代码配置（简单方式）

编辑 `gmail_forwarder.py`，找到 `main()` 函数中的配置：

```python
config = {
    'gmail_address': 'your_email@gmail.com',
    'gmail_password': 'xxxx xxxx xxxx xxxx',
    'forward_to': 'your_qq@qq.com',
    'target_smtp_server': 'smtp.qq.com',
    'target_smtp_port': 465,
    'target_smtp_user': 'your_qq@qq.com',
    'target_smtp_password': 'qq_authorization_code'
}
```

### 6. 运行程序

```bash
# 前台运行（可看日志）
python3 gmail_forwarder.py

# 后台运行
nohup python3 gmail_forwarder.py > forwarding.log 2>&1 &
```

## 部署到服务器

### 使用 systemd（推荐）

创建 `/etc/systemd/system/gmail-forwarder.service`：

```ini
[Unit]
Description=Gmail Mail Forwarder
After=network.target

[Service]
Type=simple
User=your_username
WorkingDirectory=/path/to/gmail-forward
ExecStart=/usr/bin/python3 /path/to/gmail-forward/gmail_forwarder.py
Restart=always
RestartSec=30

[Install]
WantedBy=multi-user.target
```

启动服务：

```bash
sudo systemctl daemon-reload
sudo systemctl enable gmail-forwarder
sudo systemctl start gmail-forwarder

# 查看日志
sudo journalctl -u gmail-forwarder -f
```

### 使用 Docker

创建 `Dockerfile`：

```dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY gmail_forwarder.py .
COPY config.json .

CMD ["python3", "gmail_forwarder.py"]
```

构建并运行：

```bash
docker build -t gmail-forwarder .
docker run -d --name gmail-forwarder gmail-forwarder
docker logs -f gmail-forwarder
```

### 使用 Supervisor

安装 Supervisor：

```bash
sudo apt-get install supervisor
```

创建 `/etc/supervisor/conf.d/gmail-forwarder.conf`：

```ini
[program:gmail-forwarder]
directory=/path/to/gmail-forward
command=python3 gmail_forwarder.py
autostart=true
autorestart=true
stderr_logfile=/var/log/gmail-forwarder.err.log
stdout_logfile=/var/log/gmail-forwarder.out.log
```

启动：

```bash
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start gmail-forwarder
```

## 日志

程序会生成两个日志文件：

- `gmail_forwarder.log` - 程序运行日志
- `forwarded_emails.json` - 已转发邮件记录（用于防止重复转发）

查看实时日志：

```bash
tail -f gmail_forwarder.log
```

## 常见问题

### Q: 显示 "连接失败" 或 "权限拒绝"

**A:** 检查以下几点：
1. Gmail 应用密码是否正确（16 位，需要启用 2FA）
2. 是否启用了 IMAP 访问（Gmail 设置 → 转发和 POP/IMAP）
3. 网络连接是否正常

### Q: 邮件不转发

**A:** 检查以下几点：
1. Gmail 收件箱中是否有新邮件
2. 转发目标邮箱的 SMTP 配置是否正确
3. 转发目标邮箱的授权码是否正确
4. 查看 `gmail_forwarder.log` 中的错误信息

### Q: 如何更改检查间隔？

**A:** 修改 `gmail_forwarder.py` 中 `main()` 函数最后一行的参数：

```python
forwarder.run(check_interval=300)  # 300 秒 = 5 分钟
```

改为需要的秒数，如 `check_interval=60` 表示每分钟检查一次。

### Q: 如何不转发某些邮件？

**A:** 当前版本转发所有邮件。如需选择性转发，可修改代码中的 `get_new_emails()` 方法添加过滤逻辑。

## 安全建议

1. **不要提交真实配置**：在 Git 中添加 `.gitignore`：
   ```
   config.json
   forwarded_emails.json
   gmail_forwarder.log
   *.log
   ```

2. **使用环境变量**：可修改代码从环境变量读取敏感信息：
   ```python
   import os
   gmail_password = os.getenv('GMAIL_PASSWORD')
   ```

3. **定期检查转发日志**：确保只有预期的邮件被转发

4. **使用 VPS 部署**：选择可信任的服务器提供商

## 许可证

MIT License

## 支持

如有问题或建议，欢迎提交 Issue 或 Pull Request。