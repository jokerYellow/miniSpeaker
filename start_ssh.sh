#!/bin/bash

# 语音助手 SSH 启动脚本
# 用于通过 SSH 在树莓派上运行语音助手
#
# 使用方法：
#   ./start_ssh.sh           - 前台运行（SSH断开后会退出）
#   ./start_ssh.sh --daemon  - 后台运行（SSH断开后继续运行）
#   ./start_ssh.sh --stop    - 停止后台运行的进程

set -e

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PID_FILE="$SCRIPT_DIR/.assistant.pid"
LOG_FILE="$SCRIPT_DIR/logs/nohup.log"

# 停止函数
stop_daemon() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if ps -p $PID > /dev/null 2>&1; then
            echo "停止语音助手进程 (PID: $PID)..."
            kill $PID
            rm -f "$PID_FILE"
            echo "✓ 已停止"
        else
            echo "进程不存在，清理 PID 文件..."
            rm -f "$PID_FILE"
        fi
    else
        echo "未找到运行中的进程"
    fi
    exit 0
}

# 检查是否已经在运行
check_running() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if ps -p $PID > /dev/null 2>&1; then
            echo "❌ 语音助手已经在运行 (PID: $PID)"
            echo "使用 './start_ssh.sh --stop' 停止现有进程"
            exit 1
        else
            # PID 文件存在但进程不存在，清理
            rm -f "$PID_FILE"
        fi
    fi
}

# 解析参数
DAEMON_MODE=false
if [ "$1" == "--daemon" ] || [ "$1" == "-d" ]; then
    DAEMON_MODE=true
elif [ "$1" == "--stop" ]; then
    stop_daemon
fi

echo "================================"
echo "  语音助手 SSH 启动"
echo "================================"

# 后台模式下检查是否已运行
if [ "$DAEMON_MODE" = true ]; then
    check_running
fi

# 检查虚拟环境
if [ ! -d ".venv" ]; then
    echo "❌ 未找到虚拟环境，请先运行 python -m venv .venv"
    exit 1
fi

# 激活虚拟环境
echo "激活虚拟环境..."
source .venv/bin/activate

# 检查必要的环境变量（用于音频）
echo ""
echo "配置音频环境变量..."

# 如果是通过 SSH 连接，需要设置这些环境变量才能访问音频设备
# 获取当前登录用户的音频会话信息
if [ -z "$DISPLAY" ]; then
    # SSH 环境下，尝试使用主机的默认显示
    export DISPLAY=:0
    echo "✓ 设置 DISPLAY=$DISPLAY"
fi

# PulseAudio 配置（树莓派音频）
if [ -z "$PULSE_SERVER" ]; then
    # 使用本地 PulseAudio 服务器
    export PULSE_SERVER=unix:/run/user/$(id -u)/pulse/native
    echo "✓ 设置 PULSE_SERVER=$PULSE_SERVER"
fi

# DBUS 会话（某些音频操作需要）
if [ -z "$DBUS_SESSION_BUS_ADDRESS" ]; then
    # 尝试获取当前用户的 DBUS 会话地址
    if [ -f "/run/user/$(id -u)/bus" ]; then
        export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus
        echo "✓ 设置 DBUS_SESSION_BUS_ADDRESS"
    fi
fi

# XDG 运行时目录
if [ -z "$XDG_RUNTIME_DIR" ]; then
    export XDG_RUNTIME_DIR=/run/user/$(id -u)
    echo "✓ 设置 XDG_RUNTIME_DIR=$XDG_RUNTIME_DIR"
fi

echo ""
echo "================================"
echo "  检查音频设备"
echo "================================"

# 列出可用的音频设备
echo "可用的音频输入设备："
python -c "import sounddevice as sd; print(sd.query_devices())" 2>/dev/null || echo "⚠️  无法查询音频设备"

echo ""
echo "================================"
echo "  启动语音助手"
echo "================================"
echo ""

if [ "$DAEMON_MODE" = true ]; then
    # 后台运行模式
    echo "后台运行模式（SSH 断开后继续运行）"
    echo ""
    
    # 确保日志目录存在
    mkdir -p logs
    
    # 使用 nohup 在后台运行
    nohup python src/main.py  --handsfree --recalibrate-noise > "$LOG_FILE" 2>&1 &
    PID=$!
    
    # 保存 PID
    echo $PID > "$PID_FILE"
    
    echo "✓ 语音助手已在后台启动"
    echo "  PID: $PID"
    echo "  日志文件: $LOG_FILE"
    echo "  程序日志: logs/assistant.log"
    echo ""
    echo "查看实时日志："
    echo "  tail -f $LOG_FILE"
    echo "  tail -f logs/assistant.log"
    echo ""
    echo "停止程序："
    echo "  ./start_ssh.sh --stop"
    echo ""
else
    # 前台运行模式
    echo "前台运行模式（SSH 断开后会退出）"
    echo "如需后台运行，请使用: ./start_ssh.sh --daemon"
    echo ""
    
    # 捕获退出信号
    trap 'echo ""; echo "正在关闭..."; exit 0' SIGINT SIGTERM
    
    # 启动主程序
    python src/main.py  --handsfree --recalibrate-noise
fi
