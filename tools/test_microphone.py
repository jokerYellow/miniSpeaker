#!/usr/bin/env python3
"""麦克风测试工具 - 检测环境噪音和语音水平"""

import sys
import numpy as np
import sounddevice as sd
import time

def test_microphone(duration=10, device_index=None):
    """测试麦克风并显示实时音量"""
    
    sample_rate = 16000
    chunk_duration = 0.1  # 100ms
    chunk_samples = int(chunk_duration * sample_rate)
    
    print("=" * 60)
    print("麦克风测试工具")
    print("=" * 60)
    print()
    
    if device_index is not None:
        device_info = sd.query_devices(device_index)
        print(f"设备: {device_info['name']}")
    else:
        print("设备: 默认麦克风")
    
    print(f"采样率: {sample_rate} Hz")
    print(f"测试时长: {duration} 秒")
    print()
    print("请在测试期间：")
    print("1. 保持安静 - 测量环境噪音")
    print("2. 然后说话 - 测量语音水平")
    print()
    print("-" * 60)
    
    rms_values = []
    max_rms = 0
    min_rms = float('inf')
    
    try:
        with sd.InputStream(
            samplerate=sample_rate,
            channels=1,
            dtype='int16',
            device=device_index,
            blocksize=chunk_samples,
        ) as stream:
            
            start_time = time.time()
            
            while time.time() - start_time < duration:
                chunk, overflowed = stream.read(chunk_samples)
                
                # 计算 RMS
                rms = np.sqrt(np.mean(chunk.astype(float) ** 2))
                rms_values.append(rms)
                max_rms = max(max_rms, rms)
                min_rms = min(min_rms, rms)
                
                # 显示音量条
                bar_length = int(rms / 50)  # 调整比例
                bar = "█" * min(bar_length, 60)
                
                elapsed = time.time() - start_time
                print(f"\r[{elapsed:4.1f}s] RMS: {rms:7.1f} | {bar}", end='', flush=True)
                
        print()
        print("-" * 60)
        print()
        
        # 统计分析
        rms_array = np.array(rms_values)
        mean_rms = np.mean(rms_array)
        std_rms = np.std(rms_array)
        median_rms = np.median(rms_array)
        
        # 计算百分位
        p10 = np.percentile(rms_array, 10)
        p50 = np.percentile(rms_array, 50)
        p90 = np.percentile(rms_array, 90)
        
        print("📊 音频统计:")
        print(f"   最小值: {min_rms:.1f}")
        print(f"   最大值: {max_rms:.1f}")
        print(f"   平均值: {mean_rms:.1f}")
        print(f"   中位数: {median_rms:.1f}")
        print(f"   标准差: {std_rms:.1f}")
        print()
        print(f"   10% 分位: {p10:.1f}")
        print(f"   50% 分位: {p50:.1f}")
        print(f"   90% 分位: {p90:.1f}")
        print()
        
        # 建议阈值
        # 假设安静时是低 10%，说话时是高 90%
        suggested_threshold = (p10 + p90) / 2
        
        print("💡 建议配置:")
        print(f"   环境噪音水平: {p10:.1f}")
        print(f"   语音活动水平: {p90:.1f}")
        print(f"   建议静音阈值: {suggested_threshold:.1f}")
        print()
        
        if p90 / p10 < 2:
            print("⚠️  警告: 语音和噪音水平差异较小")
            print("   建议:")
            print("   1. 靠近麦克风说话")
            print("   2. 降低环境噪音")
            print("   3. 增加麦克风增益")
        else:
            print("✅ 语音和噪音区分良好")
        
        print()
        print("=" * 60)
        
    except KeyboardInterrupt:
        print("\n\n测试已取消")
    except Exception as e:
        print(f"\n\n错误: {e}")

def list_devices():
    """列出所有音频设备"""
    print("可用的音频设备:")
    print("-" * 60)
    devices = sd.query_devices()
    for i, device in enumerate(devices):
        if device['max_input_channels'] > 0:
            default = " (默认)" if i == sd.default.device[0] else ""
            print(f"{i}: {device['name']}{default}")
            print(f"   输入通道: {device['max_input_channels']}")
            print(f"   采样率: {device['default_samplerate']} Hz")
            print()

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="麦克风测试工具")
    parser.add_argument("--list", action="store_true", help="列出所有音频设备")
    parser.add_argument("--device", type=int, help="指定设备索引")
    parser.add_argument("--duration", type=int, default=10, help="测试时长（秒）")
    
    args = parser.parse_args()
    
    if args.list:
        list_devices()
    else:
        test_microphone(duration=args.duration, device_index=args.device)
