import re
import argparse
from datetime import timedelta

def time_to_seconds(time_str):
    """
    将 H:MM:SS.ms 格式的时间字符串转换为总秒数（float）。
    例如: "0:01:52.16" -> 112.16 秒
    """
    try:
        # 正则表达式匹配 H:MM:SS.ms
        match = re.match(r'(\d+):(\d{2}):(\d{2}\.\d+)', time_str)
        if match:
            hours = int(match.group(1))
            minutes = int(match.group(2))
            seconds = float(match.group(3))
            
            return (hours * 3600) + (minutes * 60) + seconds
        
        # 兜底处理：尝试使用 timedelta 的标准解析
        parts = time_str.split(':')
        if len(parts) == 3:
            h, m, s = parts
            td = timedelta(hours=int(h), minutes=int(m), seconds=float(s))
            return td.total_seconds()

    except Exception as e:
        # 仅在解析时间格式的行中出现异常时报告
        print(f"警告：无法解析时间字符串 '{time_str}'。错误: {e}")
        return None

def seconds_to_time_str(total_seconds):
    """
    将总秒数（float）转换为 H:MM:SS.ms 格式的字符串。
    """
    if total_seconds is None:
        return "N/A"
    
    # 将浮点秒数四舍五入到毫秒，转换为整数毫秒
    total_milliseconds = int(round(total_seconds * 1000))
    
    # 计算小时、分钟、秒和毫秒
    ms = total_milliseconds % 1000
    total_seconds_int = total_milliseconds // 1000
    
    m, s = divmod(total_seconds_int, 60)
    h, m = divmod(m, 60)
    
    # 格式化输出为 H:MM:SS.ms (例如 0:01:52.160)
    # 使用 f-string，确保秒和小数部分（s + ms/1000）被视为浮点数
    return f"{h}:{m:02d}:{s + ms/1000:06.3f}" 

def find_missing_intervals(filename, time_threshold=0.001):
    """
    读取字幕文件并找出缺失字幕段的时间区间。
    
    :param filename: 字幕文件的路径。
    :param time_threshold: 被认为是缺失的时间间隔最小值（秒）。
    :return: 缺失时间区间的列表，格式为 [{"start_str": ..., "end_str": ..., "duration": ...}, ...]
    """
    last_end_time_seconds = 0.0
    missing_intervals = []
    
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            
    except FileNotFoundError:
        print(f"❌ 错误：文件未找到 '{filename}'")
        return []
    except Exception as e:
        print(f"❌ 读取文件时发生错误: {e}")
        return []

    # 匹配 'Dialogue: ...,Start,End,...' 行的正则表达式
    # 捕获组 1 和 2 分别是 Start 和 End 时间
    dialogue_pattern = re.compile(r'^Dialogue:\s*\d+,\s*(\d+:\d{2}:\d{2}\.\d+)\s*,\s*(\d+:\d{2}:\d{2}\.\d+),.*$')

    for line in lines:
        line = line.strip()
        if line.startswith("Dialogue:"):
            match = dialogue_pattern.search(line)
            
            if match:
                current_start_str = match.group(1)
                current_end_str = match.group(2)
                
                current_start_seconds = time_to_seconds(current_start_str)
                
                if current_start_seconds is None:
                    continue
                
                # 检查与上一段结束时间之间的间隔
                gap = current_start_seconds - last_end_time_seconds
                
                if gap > time_threshold:
                    # 发现缺失区间
                    missing_intervals.append({
                        "start_str": seconds_to_time_str(last_end_time_seconds),
                        "end_str": current_start_str,
                        "duration": gap
                    })
                
                # 更新上一段的结束时间
                current_end_seconds = time_to_seconds(current_end_str)
                if current_end_seconds is not None:
                    last_end_time_seconds = current_end_seconds
    
    return missing_intervals

def main():
    """主函数，处理命令行参数并运行分析。"""
    parser = argparse.ArgumentParser(
        description="检查 ASS/SRT 字幕文件中的 'Dialogue' 行，找出缺失字幕的时间区间。"
    )
    parser.add_argument(
        "filename",
        type=str,
        help="要分析的字幕文件路径。"
    )
    
    args = parser.parse_args()
    
    print(f"--- 正在分析文件: {args.filename} ---")
    missing_times = find_missing_intervals(args.filename)

    if missing_times:
        print("\n✅ 发现缺失字幕时间区间：")
        for interval in missing_times:
            print(f"   - {interval['start_str']} --> {interval['end_str']} (时长: {interval['duration']:.3f} 秒)")
    else:
        print("\n🎉 未发现明显的字幕缺失区间。")

if __name__ == "__main__":
    # --- 模拟文件创建（仅用于测试和演示）---
    filename = "test_subtitles.ass"
    data = """
[Events]
Format: Layer, Start, End, Style, Actor, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 1,0:00:00.00,0:00:24.90,Chinese,,0,0,0,,[音乐播放]
Dialogue: 1,0:00:24.90,0:00:27.56,Chinese,,0,0,0,,为DJ卡什来点掌声。谢谢。
Dialogue: 1,0:01:49.32,0:01:52.16,Chinese,,0,0,0,,我会在今天课后发布学习指南和模拟试题
Dialogue: 1,0:01:53.80,0:02:01.08,Chinese,,0,0,0,,所有资料都已准备就绪，只是还没在Piazza上发布
Dialogue: 1,0:02:01.08,0:02:02.88,Chinese,,0,0,0,,模拟测试的题型结构大致会
"""
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(data)
    # ----------------------------------------
    
    # 运行主函数
    # 注意：在实际命令行中运行时，需要用户提供文件名参数。
    # 如果您直接运行此文件，它会使用上面模拟创建的 "test_subtitles.ass" 文件。
    # 为了演示命令行参数，我们不直接调用 main()，而是依赖用户在命令行中执行。
    # 仅保留 __name__ == "__main__": 的结构，但在 notebook 环境中，您可以直接调用 find_missing_intervals(filename)
    
    # 在这里添加一个方便的测试运行（假设用户没有传入参数时使用模拟文件）：
    try:
        main()
    except SystemExit as e:
        # 如果没有传入参数，argparse 会触发 SystemExit(2)，我们捕获它以允许其他测试
        if e.code == 2:
            print(f"\n💡 提示：运行脚本时请传入文件名参数，例如：python check_subs.py {filename}")