# SSH 远程运行语音助手指南

## 快速启动

```bash
cd ~/Documents/assistant
./start_ssh.sh
```

## 方法一：直接 SSH 运行（推荐用于测试）

### 1. SSH 连接到树莓派
```bash
ssh yaqinghuang@192.168.50.127
```

### 2. 运行启动脚本
```bash
cd ~/Documents/assistant
./start_ssh.sh
```

**注意**：这种方式关闭 SSH 连接后程序会退出。

---

## 方法二：后台运行（推荐用于长期运行）

### 使用 tmux（推荐）

#### 安装 tmux（如果未安装）
```bash
sudo apt install tmux
```

#### 启动会话
```bash
# 创建新会话
tmux new -s assistant

# 在会话中运行
cd ~/Documents/assistant
./start_ssh.sh
```

#### 分离会话
按键：`Ctrl+B` 然后按 `D`

#### 重新连接
```bash
tmux attach -t assistant
```

#### 停止助手
重新连接后按 `Ctrl+C`

---

## 方法三：使用 systemd 服务（最稳定）

### 1. 创建服务文件

```bash
sudo nano /etc/systemd/system/voice-assistant.service
```

内容：
```ini
[Unit]
Description=Voice Assistant
After=network.target sound.target pulseaudio.service

[Service]
Type=simple
User=yaqinghuang
WorkingDirectory=/home/yaqinghuang/Documents/assistant
Environment="DISPLAY=:0"
Environment="PULSE_SERVER=unix:/run/user/1000/pulse/native"
Environment="DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
Environment="XDG_RUNTIME_DIR=/run/user/1000"
ExecStart=/home/yaqinghuang/Documents/assistant/.venv/bin/python /home/yaqinghuang/Documents/assistant/src/main.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### 2. 启用并启动服务

```bash
# 重新加载配置
sudo systemctl daemon-reload

# 启动服务
sudo systemctl start voice-assistant

# 设置开机自启
sudo systemctl enable voice-assistant

# 查看状态
sudo systemctl status voice-assistant

# 查看日志
sudo journalctl -u voice-assistant -f
```

### 3. 管理服务

```bash
# 停止
sudo systemctl stop voice-assistant

# 重启
sudo systemctl restart voice-assistant

# 禁用开机自启
sudo systemctl disable voice-assistant
```

---

## 常见问题排查

### 1. 音频设备无法访问

**问题**：`Cannot connect to server socket`

**解决**：
```bash
# 检查 PulseAudio 是否运行
pulseaudio --check
echo $?  # 应该返回 0

# 如果没有运行，启动它
pulseaudio --start

# 检查音频设备
pactl list sinks short
pactl list sources short
```

### 2. 蓝牙音频设备

如果使用蓝牙音箱/耳机：

```bash
# 连接蓝牙设备
bluetoothctl
> connect 50:4F:3B:F3:D2:D3

# 检查设备是否可用
pactl list sinks short | grep bluez
```

### 3. 权限问题

```bash
# 确保用户在 audio 组
groups | grep audio

# 如果不在，添加到 audio 组
sudo usermod -a -G audio $USER

# 重新登录生效
```

### 4. 查看实时日志

```bash
# 程序日志
tail -f logs/assistant.log

# 对话记录
tail -f logs/conversations.json

# 系统服务日志（如果使用 systemd）
sudo journalctl -u voice-assistant -f
```

### 5. 测试麦克风

```bash
cd ~/Documents/assistant
source .venv/bin/activate
python tools/test_microphone.py --duration 10
```

---

## 性能优化建议

### 1. 减少 SSH 延迟
在本地 `~/.ssh/config` 中添加：
```
Host raspberrypi
    HostName 192.168.50.127
    User yaqinghuang
    ServerAliveInterval 60
    ServerAliveCountMax 3
    TCPKeepAlive yes
```

### 2. 使用本地显示器（如果有）
如果树莓派连接了显示器，直接在本地终端运行效果更好。

### 3. 监控资源使用
```bash
# 查看 CPU 和内存
htop

# 查看进程
ps aux | grep python
```

---

## 停止程序

### 直接运行时
按 `Ctrl+C`

### tmux 会话
```bash
tmux attach -t assistant
# 然后按 Ctrl+C
```

### systemd 服务
```bash
sudo systemctl stop voice-assistant
```

---

## 调试技巧

### 1. 详细日志模式
修改 `config/.env`：
```bash
LOG_LEVEL=DEBUG
```

### 2. 测试音频播放
```bash
# 测试扬声器
speaker-test -t wav -c 2

# 播放音频文件
aplay test.wav

# 使用 PulseAudio
paplay test.wav
```

### 3. 测试麦克风录音
```bash
# 录制 5 秒
arecord -d 5 -f cd test.wav

# 播放录音
aplay test.wav
```

---

## 自动重启脚本

如果不想用 systemd，可以使用简单的重启脚本：

创建 `run_forever.sh`：
```bash
#!/bin/bash
while true; do
    ./start_ssh.sh
    echo "程序退出，5秒后重启..."
    sleep 5
done
```

运行：
```bash
chmod +x run_forever.sh
tmux new -s assistant
./run_forever.sh
# 按 Ctrl+B D 分离会话
```
