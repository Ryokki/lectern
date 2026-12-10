import os
import re
import time
import requests
from typing import List, Dict, Union
from openai import OpenAI
import argparse
translation_text = """
[START_SEG1]
就需要去获取数据。
[END_SEG1]

[START_SEG2]
这种情况下要面临的挑战是
[END_SEG2]

[START_SEG3]
数据可能以不同于索引定义的方式
[END_SEG3]

[START_SEG4]
存储在我们的表页面中
[END_SEG4]

[START_SEG5]
[END_SEG5]

[START_SEG6]
所以索引或许能帮我们更快地
[END_SEG6]
"""
pattern = r'\[START_SEG(\d+)\](.*?)\[END_SEG\1\]'
matches = re.findall(pattern, translation_text, re.DOTALL)

# Create a dictionary to store translations by segment number
translations_dict = {int(num): text.strip() for num, text in matches}
print(translations_dict)