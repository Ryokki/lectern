import re
import argparse
import sys

def time_to_seconds(time_str):
    """
    将 H:MM:SS.ms 格式的时间字符串转换为总秒数（float）。
    """
    try:
        match = re.match(r'(\d+):(\d{2}):(\d{2}\.\d+)', time_str.strip())
        if match:
            hours = int(match.group(1))
            minutes = int(match.group(2))
            seconds = float(match.group(3))
            return (hours * 3600) + (minutes * 60) + seconds
        
        parts = time_str.split(':')
        if len(parts) == 3:
            h, m, s = parts
            return int(h) * 3600 + int(m) * 60 + float(s)
    except Exception:
        return None
    return None

def read_template(filename):
    """
    读取模板文件，保留所有非 Dialogue 的行（头部、样式、格式定义）。
    """
    header_lines = []
    try:
        with open(filename, 'r', encoding='utf-8-sig') as f:
            lines = f.readlines()
            for line in lines:
                # 保留所有非 Dialogue 行
                # 这样可以保留 [Script Info], [V4+ Styles], [Events] 以及 Format: 行
                if not line.strip().startswith('Dialogue:'):
                    header_lines.append(line.rstrip()) 
    except Exception as e:
        print(f"❌ 读取模板文件 '{filename}' 失败: {e}")
        sys.exit(1)
        
    return header_lines

def parse_dialogues(filename, priority):
    """
    读取字幕文件，只提取 Dialogue 行并解析时间。
    priority: 0 (Path1/上) 或 1 (Path2/下)
    """
    events = []
    # 正则匹配 Dialogue 行的时间
    pattern = re.compile(r'^Dialogue:\s*\d+,\s*(\d+:\d{2}:\d{2}\.\d+)\s*,\s*(\d+:\d{2}:\d{2}\.\d+),.*$')

    try:
        with open(filename, 'r', encoding='utf-8-sig') as f:
            lines = f.readlines()
            
        for line in lines:
            line = line.strip()
            if line.startswith("Dialogue:"):
                match = pattern.search(line)
                if match:
                    start_str = match.group(1)
                    start_seconds = time_to_seconds(start_str)
                    
                    if start_seconds is not None:
                        events.append({
                            'start': start_seconds,
                            'line': line,
                            'priority': priority
                        })
    except Exception as e:
        print(f"⚠️ 警告: 读取字幕源 '{filename}' 时出错: {e}")
        # 不退出，允许部分合并
        return []

    return events

def merge_and_write(template_path, path1, path2, output_path):
    print(f"1. 读取模板: {template_path}")
    header_lines = read_template(template_path)
    
    print(f"2. 读取 Path1 (Priority 0): {path1}")
    events1 = parse_dialogues(path1, 0)
    
    print(f"3. 读取 Path2 (Priority 1): {path2}")
    events2 = parse_dialogues(path2, 1)
    
    # --- 核心排序逻辑 ---
    # 合并列表
    all_events = events1 + events2
    
    # 排序规则：
    # 1. start (开始时间) 升序
    # 2. priority (优先级) 升序 (时间相同时，Path1 排在 Path2 前面)
    print(f"4. 正在合并并排序 {len(all_events)} 条字幕...")
    all_events.sort(key=lambda x: (x['start'], x['priority']))
    
    # --- 写入文件 ---
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            # 写入模板头部
            for line in header_lines:
                f.write(line + "\n")
            
            # 确保头部和正文之间有空行（如果模板末尾没有空行的话）
            # 不过通常 ASS 不严格要求，但为了美观
            if header_lines and header_lines[-1].strip() != "":
                pass 

            # 写入排序后的 Dialogue
            for event in all_events:
                f.write(event['line'] + "\n")
                
        print(f"✅ 成功! 文件已保存至: {output_path}")
        
    except Exception as e:
        print(f"❌ 写入输出文件失败: {e}")
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="合并 ASS 字幕：基于 Template 样式，合并 Path1 和 Path2 的时间轴。")
    
    # 定义4个位置参数
    parser.add_argument("template", help="模板 ASS 文件 (提供样式和头部信息)")
    parser.add_argument("path1", help="第一路字幕文件 (优先展示，通常为中文)")
    parser.add_argument("path2", help="第二路字幕文件 (次要展示，通常为英文)")
    parser.add_argument("output", help="输出 ASS 文件路径")
    
    args = parser.parse_args()
    
    merge_and_write(args.template, args.path1, args.path2, args.output)

if __name__ == "__main__":
    main()