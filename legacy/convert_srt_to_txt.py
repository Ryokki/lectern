import sys
import re
import argparse

def parse_srt_block(block):
    """
    解析单个SRT块，返回 (开始时间, 文本内容)
    """
    lines = block.strip().split('\n')
    
    # 一个有效的块通常至少有3部分：序号、时间轴、文本
    # 但为了健壮性，我们主要寻找时间轴行
    if len(lines) < 2:
        return None

    # 正则匹配时间轴: 00:00:00,000 --> 00:00:29,000
    # 我们只需要前半部分的 HH:MM:SS
    time_pattern = re.compile(r'(\d{2}:\d{2}:\d{2}),\d{3} -->')
    
    start_time = None
    text_start_index = 0

    # 寻找包含时间轴的那一行
    for i, line in enumerate(lines):
        match = time_pattern.match(line)
        if match:
            start_time = match.group(1) # 提取 00:00:00
            text_start_index = i + 1
            break
    
    if not start_time:
        return None

    # 提取时间轴之后的所有行作为文本，并用空格连接（处理多行字幕的情况）
    text_lines = [line.strip() for line in lines[text_start_index:]]
    # 过滤掉空行
    text_lines = [t for t in text_lines if t]
    full_text = ' '.join(text_lines)

    return f"{start_time}: {full_text}"

def convert_srt(input_file, output_file):
    try:
        # 使用 utf-8 编码读取，如果文件有 BOM 头可以使用 utf-8-sig
        with open(input_file, 'r', encoding='utf-8') as f:
            content = f.read()

        # SRT 块通常由空行分隔
        # 使用正则 split 处理不同操作系统的换行符 (\n, \r\n)
        blocks = re.split(r'\n\s*\n', content)
        
        results = []
        for block in blocks:
            if not block.strip():
                continue
            
            line_output = parse_srt_block(block)
            if line_output:
                results.append(line_output)

        # 写入结果
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(results))
            
        print(f"成功！已将内容写入: {output_file}")
        print(f"共处理了 {len(results)} 条字幕。")

    except FileNotFoundError:
        print(f"错误: 找不到文件 '{input_file}'")
    except Exception as e:
        print(f"发生错误: {e}")

if __name__ == "__main__":
    # 设置命令行参数
    parser = argparse.ArgumentParser(description="将SRT字幕转换为紧凑文本格式")
    parser.add_argument("input", help="输入的 .srt 文件路径")
    parser.add_argument("output", help="输出的 .txt 文件路径")

    args = parser.parse_args()

    convert_srt(args.input, args.output)