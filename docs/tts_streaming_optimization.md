# TTS 流式输出优化说明

## 已实现的优化

### 1. 分块流式下载 ✅
- 使用 `iter_bytes(chunk_size=32768)` 分块接收数据
- 每个数据块立即写入文件并 flush
- 32KB 大块减少网络往返次数

### 2. 流式 API 调用 ✅
```python
with client.audio.speech.with_streaming_response.create(...) as response:
    for chunk in response.iter_bytes(chunk_size=32768):
        f.write(chunk)
        f.flush()
```

## 性能测试结果

- **首个数据块到达**: ~1.5 秒
- **完整下载时间**: ~1.6 秒
- **文件大小**: 50-115 KB（取决于文本长度）

## 瓶颈分析

### 1. API 生成延迟（主要瓶颈）
- 云端 TTS 服务器生成语音需要 1-2 秒
- 这是云端模型推理时间，无法通过客户端优化
- 解决方案：
  - ✅ 使用流式 API（已实现）
  - ⏳ 预加载常用语音（未实现）
  - ⏳ 使用本地 TTS 模型（Piper）

### 2. 网络传输延迟
- 数据传输时间：~0.1 秒
- 相对较小，不是主要瓶颈

## 进一步优化方案

### 短期优化（可立即实现）

#### 1. 预加载常用语音
```python
# 在启动时预生成常用回复的语音
COMMON_PHRASES = [
    "好的，我明白了",
    "让我想想",
    "抱歉，我没听清楚",
    "还有什么可以帮您的吗？"
]
```

#### 2. 智能缓存预热
- 根据用户历史对话预测可能的回复
- 提前生成并缓存高概率回复

#### 3. 并行处理
```python
# LLM 生成回复的同时，预测可能需要的 TTS
async def parallel_generate():
    llm_task = asyncio.create_task(get_llm_response())
    # 如果能预测回复，可以提前开始 TTS
    tts_task = asyncio.create_task(预测性_tts())
```

### 长期优化（需要更多开发）

#### 1. 本地 TTS 引擎（Piper）
- **优势**：
  - 响应时间 < 500ms
  - 无网络依赖
  - 无 API 费用
- **劣势**：
  - 音质略低于云端
  - 需要本地存储模型（~50MB）
  - CPU 占用较高

#### 2. 实时流式 TTS
- 使用支持真正流式输出的 TTS 模型
- 边生成边播放（如 Bark、GPT-SoVITS）
- 可将延迟降低到 < 1 秒

#### 3. 混合策略
```python
if 文本长度 < 20字:
    使用本地 Piper（快速响应）
elif 网络良好:
    使用云端 TTS（高质量）
else:
    使用缓存 or 本地引擎
```

## 用户体验建议

### 1. 添加语音提示
```python
# 在 TTS 生成时播放提示音
play_notification_sound()  # "叮" 一声
await tts_service.speak(response)
```

### 2. 视觉反馈
```python
print("🔊 正在生成语音...")  # 让用户知道正在处理
print("▶️  开始播放")
```

### 3. 渐进式播放
- 长文本分段生成
- 第一段准备好就开始播放
- 后续段落在后台继续生成

## 推荐配置

```env
# 当前最优配置
TTS_ENGINE=edge-tts
TTS_CACHE_ENABLED=true
TTS_TIMEOUT=10

# 如需更快响应（音质略降）
# TTS_ENGINE=piper-tts
# TTS_FALLBACK_ENGINE=edge-tts
```

## 总结

当前实现已经做了充分的流式优化：
- ✅ 分块下载（32KB）
- ✅ 立即刷新缓冲区
- ✅ 流式 API 调用
- ✅ 首包延迟 ~1.5 秒

主要瓶颈在 API 生成时间（无法客户端优化）。如需更快响应：
1. 短期：实现预加载和智能缓存
2. 长期：集成本地 Piper-TTS 引擎
