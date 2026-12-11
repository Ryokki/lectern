# Lectern 竞品调研

调研日期：2026-12-10。GitHub 数据（star、最近 push 时间、许可证、语言）取自当天的 GitHub REST API。除非标注「二手」，所有事实都来自官网、官方文档、GitHub README 或源码。查不到一手来源的会直接写「未找到一手来源」。

---

## 1. 一句话结论与 5 条关键启示

**一句话结论**：「把外语视频翻成好字幕」这件事已经被开源项目（VideoLingo、pyVideoTrans、OpenCreator）和浏览器插件（沉浸式翻译 AI 字幕）做得很充分；「把视频变成总结、闪卡、测验、AI 对话」也被 BibiGPT、NoteGPT、NotebookLM、YouTube Ask 做烂了。没人占住的位置是：**以「一门外语技术课」为单位，提供可信、可追溯的逐句双语稿，并在它上面做真正的主动学习闭环（在视频原时刻出题，FSRS 复习，错了能跳回讲解那一秒）**。Lectern 应该守在这个交叉点上，不要和两边的通用工具比功能数量。

**对 Lectern 最重要的 5 条启示**

1. **翻译流水线本身不是护城河，「课程级一致性 + 可追溯」才是。** VideoLingo（约 1.96 万 star）的做法已经和 Lectern 非常接近：NLP + LLM 切句，术语表（自定义 + AI 抽取），先忠实直译再「反思 + 意译」两步，取前 3 行和后 2 行做上下文，翻译后再按字幕长度切分并对齐。沉浸式翻译 Pro 的「AI 字幕」也已经在做 LLM 智能断句和结合上下文调整语序。Lectern 真正不同的是：术语表在**整门课**层面持久化、用户确认过的术语不被覆盖、每次机器修改都保留原文和理由、可疑句会被标出来。宣传和后续投入都应该放在这里。
2. **course2md 是最直接的开源对手，它说明「课件截图」是网课学习的刚需。** course2md（MIT，Rust，2026-08 创建，3 个多月 556 star）主打本地 ASR、每换一页幻灯片截一张图、截图下面放对应讲解，并且**把幻灯片截图连同文本一起交给视觉 LLM 来纠正术语拼写**。BibiGPT 也上线了「PPT 关键帧提取」。Lectern 的学习页目前没有课件维度，这是最值得补的一块。
3. **总结、闪卡、测验、AI 对话已经被做成标配，但没有一家把复习闭环做完整。** NotebookLM 的闪卡和测验能「解释为什么答错」并附引用，但官方材料里没有提到间隔复习。Readwise 用的是自研的半衰期衰减，不是 FSRS。BibiGPT 和 NoteGPT 卖的都是总结。**「视频内检查点题 + FSRS + 回链到视频那一秒」目前没人做**，这是 Lectern 路线图里最有空间的一项。
4. **本地优先已经从小众变成趋势，但需要工程上的可靠性做支撑。** course2md 默认本地识别、AI 默认关闭，用原子替换保证「新结果不比旧结果差才替换」，手动改过的文件会以 `.edited` 名保留。BibiGPT 也加了「本地隐私模式」。Lectern 用本地文件作为唯一真相源（ADR 0001），方向是对的，可以直接借鉴 course2md 的「不覆盖用户编辑」和「重跑不变差」这两条规则。
5. **TTS 配音和文章双语阅读已经很拥挤，学习价值也不高，应该降低优先级。** 配音有 VideoLingo、pyVideoTrans、OpenCreator（GPT-SoVITS、CosyVoice、F5-TTS 等）和 ElevenReader（1000+ 音色）；文章双语阅读有沉浸式翻译和 Readwise Reader + Ghostreader。Lectern 只有在这些内容能**进入同一个概念和复习层**时才值得做，单独做没有优势。

---

## 2. 竞品一览表

重叠度指和 Lectern「外语技术课 → 可信双语稿 → 主动学习」定位的重叠程度。

| 名称 | 形态 | 开源 | 价格（一手） | 核心功能 | 目标用户 | 与 Lectern 重叠度 |
|---|---|---|---|---|---|---|
| **course2md** | 本地桌面 App + CLI（macOS/Win/Linux） | 是，MIT，Rust，556★ | 免费 | 课程视频 → 每页幻灯片截图 + 对应文字稿 → Markdown/HTML 笔记；本地 ASR；可选 LLM 校对、总结、双语 | 复习网课、自学公开课的学习者 | **高**（同场景，但偏笔记，不偏翻译） |
| **VideoLingo** | 本地 Streamlit + HTTP API；另有 videolingo.io | 是，Apache-2.0，Python，19,563★ | 开源免费；托管版价格未找到一手来源 | ASR + 词级对齐 → 切句 → 术语 → 直译 + 意译 → 字幕切分对齐 → 配音 | 视频搬运、字幕组 | **高**（翻译流水线几乎同构，目标是「出片」而不是学习） |
| **pyVideoTrans** | 本地 GUI/CLI/WebUI | 是，GPL-3.0，Python，20,017★ | 免费 | ASR → 字幕翻译 → 多角色配音 → 合成；每个阶段可暂停人工校对 | 视频翻译、配音用户 | 中 |
| **OpenCreator（原 KrillinAI）** | 本地桌面 + Web，基于 Codex CLI | 是，Apache-2.0，TypeScript，15,000★ | 免费（需自备模型） | 创作者工作台：视频翻译（LLM 分段、对齐、术语）、配音、生图、小红书文案等 | 内容创作者 | 低到中 |
| **沉浸式翻译（视频字幕）** | 浏览器插件 + Web | 否 | Pro ¥69/月 或 ¥588/年；Max ¥199/月 或 ¥1599/年 | 60+ 平台双语字幕；Pro 的「AI 字幕」做 LLM 智能断句 + 上下文，每月 50 个视频；导出 SRT | 看外语视频的中文用户 | **中高**（覆盖「边看边懂」，没有学习闭环） |
| **Language Reactor** | Chrome 插件 | 否 | 有内购，Pro 价格未找到一手来源 | Netflix/YouTube 双语字幕、弹出词典、精确播放控制、文本导入 + TTS | 语言学习者 | 低到中（学的是语言，不是课程内容） |
| **Trancy** | 浏览器插件 + Web | 否 | Free / Premium / Premium + Advanced AI（页面上价格是占位符，未取到） | AI 双语字幕、语法分析、查词、收藏词句、YouTube AI 转写（每天 40 到 60 个视频） | 语言学习者 | 低到中 |
| **YouTube 自动字幕 / 自动翻译** | 平台内置 | 否 | 免费 | 机器学习生成字幕，并可自动翻译成字幕 | 所有观众 | 中（这是「默认选项」，也是 Lectern 的质量基线） |
| **YouTube Ask（对话式 AI）** | 平台内置 | 否 | 免费（需登录） | 对正在看的视频提问、总结、推荐相关内容 | 所有观众 | 低到中 |
| **BibiGPT** | 云 Web + 桌面客户端 + 插件 + API | 否 | Plus $19.80/月，Pro $34.80/月（原价，取自 2026-06 官方公告） | 一键总结、思维导图、字幕列表、AI 对话、PPT 关键帧、本地隐私模式、小红书图、播客生成等 | 泛知识消费者 | 中（Lectern 明确的「反面」） |
| **NoteGPT** | 云 Web + 插件 | 否 | Pro $9.99/月，Unlimited $29/月，Max $99/月 | YouTube 总结、思维导图、翻译、AI 对话、声音克隆 | 泛学习和办公 | 低到中 |
| **Glasp YouTube Summary** | 浏览器插件 | 否 | 免费（有限额）；付费从 $15/月起 | 转写侧栏、带时间戳要点、划线笔记，导出到 Notion/Obsidian | 知识工作者 | 低 |
| **Eightify** | 浏览器插件 | 否 | 未找到一手来源（官网被 Cloudflare 拦截） | YouTube 总结 | 泛用户 | 低 |
| **NotebookLM（帮助中心现已改名为 Gemini Notebook）** | 云 | 否 | 免费，有额度；付费档位未核实 | 以资料为依据的对话、Audio/Video Overview、闪卡、测验、Learning Guide；YouTube 只导入转写 | 学生、研究者 | 中（学习闭环的一半） |
| **Readwise Reader + Readwise** | 云 + 多端 App | 否 | Full $9.99/月，Reader only $7.99/月（按年付） | 稍后读、YouTube 视频配同步转写、划线、Ghostreader AI、Daily Review / Mastery 闪卡 | 重度阅读者 | 中（「阅读 → 划线 → 复习」闭环的标杆） |
| **ElevenReader** | 云 + App | 否 | Free 每月 10 小时 TTS；Ultra $11/月 或 $99/年 | 文档和网页转语音，1000+ 音色，有声书 | 听书用户 | 低 |
| **LingQ** | 云 + App + 导入插件 | 否 | Premium 价格未在首页列出 | 从 YouTube/播客/文章导入内容，点词查义，跟踪生词 | 语言学习者 | 低 |
| **Anki + FSRS** | 本地桌面 + 移动 + AnkiWeb | Anki 开源 | 桌面版免费 | 间隔复习；FSRS 可选，可设目标保留率，可用自己的复习历史拟合参数 | 所有记忆型学习者 | 中（Lectern 复习层的底座或参照） |
| **Coursera Coach** | 平台内 | 否 | 随平台提供 | 课内答疑、「Help me practice」练习反馈；平台另有 AI 配音课程 | Coursera 学员 | 中（「课内 AI 讲解」的直接参照） |
| **Snipd** | App | 否 | 有 Free 档，价格未列出 | 播客 AI snips（三击耳机保存片段 + 转写 + 总结）、章节、导出到 Readwise/Notion/Obsidian | 播客学习者 | 低（交互值得借鉴） |

---

## 3. 逐个竞品

### 3.1 course2md（用户点名）

**它是什么**：GitHub 项目 [mizorewww/course2md](https://github.com/mizorewww/course2md)，官网 [vibewatching.xyz](https://vibewatching.xyz)。MIT 许可，Rust 实现（桌面 GUI 基于 gpui），2026-08-31 创建，截至调研日 556 star、最新版本 v3.0.2，当天仍有提交。README 的定位是：「Turn lecture videos into illustrated notes you can read, search and keep」。

**做了什么**（来源：[README](https://github.com/mizorewww/course2md/blob/main/readme.md)、[docs/DESIGN.md](https://github.com/mizorewww/course2md/blob/main/docs/DESIGN.md)）
- 输入是 YouTube、Bilibili 或本地视频。有平台字幕就直接用，没有才跑 ASR。
- 两条并行支路：
  - **画面支路**：ffmpeg 定时灰度采样，在 ROI 上做 SSIM 比较，加 cooldown 去抖，用三状态机（last_emitted / candidate / 发射）决定何时截图。`--slide-mode stable` 会等画面稳定后再截，从而跳过 PPT 动画的中间帧。
  - **语音支路**：Apple Silicon 上走 Silero VAD + **Qwen3-ASR**（CoreML/MLX，基于 speech-swift）；其他平台走 llama-server + Qwen3-ASR GGUF；Intel NPU 走 OpenVINO Whisper；也可以选云端 API（例如 qwen3-asr-flash）。
- **时间线合并**：每段语音按时间中点归到对应截图下；跨截图边界时只在句读或空格处拆开。原始事件全部写入 `timeline.jsonl`。
- **可选 AI（默认关闭）**：段落校对（保留 `raw` 原文）、总结、LaTeX 公式、**双语笔记**。双语是 v2.0.0 加的：校对后在每段下方附上译文，支持 8 种语言（[v2.0.0 发布说明](https://github.com/mizorewww/course2md/blob/main/docs/releases/v2.0.0.md)）；v3.0.0 起 `--translate` 接受任意语言（[v3.0.0 发布说明](https://github.com/mizorewww/course2md/blob/main/docs/releases/v3.0.0.md)）。DESIGN.md 的「非目标」仍写着「不做说话人分离或翻译」，可见翻译只是附加功能。
- 校对和翻译都按批进行：每批最多 20 段、1500 字符（源码 [crates/c2m-ai/src/llm.rs](https://github.com/mizorewww/course2md/blob/main/crates/c2m-ai/src/llm.rs)）。默认 prompt 规定「不得概括、扩写、翻译、增删实质内容」。
- 产品形态：笔记库（嵌套文件夹、搜索）、任务队列（可暂停、恢复、重排，失败后只重做没完成的部分）、截图浏览视图、10 套主题，导出 Markdown、HTML、zip、JSON。

**值得借鉴的思路**
- **视觉辅助术语纠错**：[issue #5](https://github.com/mizorewww/course2md/issues/5) 在 v1.1.0 中实现。每批校对请求都附上该段对应的幻灯片截图（base64 JPEG，OpenAI 兼容格式）。端到端测试中，「Neo Vimcuber needs.」被纠正为「Neovim, Kubernetes.」。端点不支持图片时，这一批自动退回纯文本。这对 Lectern 的 correct 和 terms 阶段非常有价值：技术课的专有名词几乎都写在幻灯片上，而 ADR 0003 已经承认 ASR 不做词表偏置、只能靠纠错阶段补救。
- **重跑不变差**：新结果在任何一个尝试过的部分上不如旧笔记时，不替换旧笔记，并且已付费的结果仍保留在任务进度里。手动改过的文件以 `.edited` 名保留（DESIGN.md）。
- **请求身份含 prompt**：发给服务的 prompt 固定为简体中文，不随界面语言变化，这样换语言后恢复任务不会重发已经完成的请求（DESIGN.md）。和 Lectern 的 LLM 缓存键设计是同一个问题。
- **下载模型必须先问**：CLI 会说明模型名、大小和存放位置，再问 `[y/N]`；在非交互环境下直接退出并返回错误码 `model_required`。

**不足与痛点**
- [issue #25](https://github.com/mizorewww/course2md/issues/25)：英文 YouTube 视频默认选中了机器翻译字幕轨（zh-Hans-en），被 429 限流后整单失败，也没有回退到原语言轨。
- [issue #26](https://github.com/mizorewww/course2md/issues/26)：YouTube 滚动式自动字幕只做了整条去重，行级重叠没处理，笔记文字重复了约 3 倍。
- [issue #99](https://github.com/mizorewww/course2md/issues/99)：模型「下载 → 校验失败 → 删除重下」的死循环。
- 定位是「笔记」：没有逐句时间对齐的双语稿学习页，没有术语表，也没有复习。翻译以段落为单位附在后面，不是 Lectern 那种「整句意译 → 再切字幕段」。

**衍生项目**：[evanielyforquilhinha-hub/course2md-learning](https://github.com/evanielyforquilhinha-hub/course2md-learning)（5★，二次开发成「分步学习讲义」）、[qch7/course2md](https://github.com/qch7/course2md)（1★，宣称支持 Anki 导出和 Obsidian 同步）。两者都还很早期，但说明「课程视频 → 学习材料 → Anki」是有人在走的方向。

**对 Lectern 的意义**：这是同场景下最直接的开源对手，也是最好的参照。它的强项是课件截图和多平台打包，Lectern 的强项是翻译质量、术语一致性和可追溯性。**建议吸收它的「幻灯片关键帧 + 视觉纠错」**，同时坚持自己的翻译优先定位。

### 3.2 VideoLingo

**事实**：[Huanshere/VideoLingo](https://github.com/Huanshere/VideoLingo)，Apache-2.0，Python，19,563★，最近 push 是 2026-11-13（[README](https://github.com/Huanshere/VideoLingo/blob/main/README.md)）。
- ASR 默认用本地 **Qwen3-ASR + Qwen3-ForcedAligner** 做词级识别和对齐；也可以选 ElevenLabs 或 MAI-Transcribe-2；WhisperX 需要手动安装。Apple Silicon 上用 MLX。
- 流水线（看 `core/` 下的文件编号）：`_1_ytdlp` → `_2_asr` → `_3_1_split_nlp`（spaCy 按标点、逗号、连接词、句法根切分）→ `_3_2_split_meaning`（LLM 语义切分）→ `_4_1_summarize`（生成主题摘要 + 术语表，与 `custom_terms.xlsx` 里的自定义术语合并）→ `_4_2_translate` → `_5_split_sub`（按字幕长度再切分，LLM 对齐原文和译文）→ 字幕、配音。
- **翻译策略**（源码 [_4_2_translate.py](https://github.com/Huanshere/VideoLingo/blob/main/core/_4_2_translate.py)、[translate_lines.py](https://github.com/Huanshere/VideoLingo/blob/main/core/translate_lines.py)、[prompts.py](https://github.com/Huanshere/VideoLingo/blob/main/core/prompts.py)）：
  - 按约 600 字符或 10 句分块。
  - 上下文是前一块的最后 3 行和后一块的前 2 行，再加上全片主题摘要，以及本块中出现的术语（「things to note」）。
  - 第一步「faithfulness」直译。开启 `reflect_translate` 后，第二步「expressiveness」输出 `reflect`（对直译的反思）和 `free`（意译）。第二步失败时退回直译，不中断。
  - 翻译完成后，用相似度把译文和原分块对齐，对不上就报错。
- 产品：Streamlit 界面，每一步都能暂停、恢复、停止，有进度续跑和 LLM 响应缓存，提供本地 HTTP API 方便 agent 调用。

**值得借鉴**
- 「直译 → 反思 → 意译」的三栏 JSON 天然可追溯。Lectern 已经有 draft + review 两步，可以考虑把 review 的「理由」字段像 VideoLingo 的 `reflect` 一样固定输出并展示出来（Lectern 现在只对改写过的句子展示理由）。
- 术语表分两层：自定义 + AI 抽取，并且 AI 抽取时排除已有术语（`get_summary_prompt` 里的「Existing Terms … exclude」）。这和 Lectern 的「确认过的术语不覆盖」是同一个思路。
- 字幕宽度按 CJK 和拉丁字符分别计算，译文允许占 1.65 行再切（`_5_split_sub.py`），这个参数可以参考。

**不足与痛点**
- [issue #202](https://github.com/Huanshere/VideoLingo/issues/202)：用户用本地 qwen2.5:32b 跑完 32 集，评价质量不错，但多人报告 32B 模型经常出 JSON 错误，72B 才稳定。维护者在测试中发现只有 Claude 能稳定完成复杂切句和对齐。README 的「Current Limitations」也承认 LLM 输出必须满足 JSON 结构。
- [issue #154](https://github.com/Huanshere/VideoLingo/issues/154)：两句之间停顿很长时，WhisperX 强制对齐会导致时间轴漂移，背景音乐会让情况更糟。
- 定位是「字幕组 / 视频搬运」（README 标题就是「一键全自动视频搬运 AI 字幕组」），输出是成片和字幕文件，没有学习页，也没有课程级术语库（术语表按单个视频工作）。

**对 Lectern 的意义**：它证明 Lectern 的翻译设计是对的（ADR 0002「先整句翻译再切段」和 VideoLingo 的路线一致），也说明**光有这套设计不构成差异**。差异要落在课程级术语、可疑句复核和学习页上。

### 3.3 pyVideoTrans

**事实**：[jianchang512/pyvideotrans](https://github.com/jianchang512/pyvideotrans)，GPL-3.0，Python，20,017★，调研当天仍有 push（[README](https://github.com/jianchang512/pyvideotrans/blob/main/README.md)，[架构文档](https://github.com/jianchang512/pyvideotrans/blob/main/docs/architecture.md)）。
- 9 阶段流水线，用 5 个布尔标志控制跳过哪些阶段。默认 ASR 是 Faster-Whisper large-v3-turbo，支持 20 多种 ASR、20 多个翻译渠道和多种 TTS，还有说话人分离和多角色配音。
- **翻译以 SRT 行为单位**：译完校验前后行数；行数不一致时按时间轴匹配对齐。缓存用 MD5（架构文档 §8.3）。
- 「发送完整字幕」选项会把带行号和时间轴的字幕整批发给 LLM 以提供上下文；「每批字幕行数」需要用户自己调（这一条来自官方论坛的问答，属于半一手：[#4223](https://bbs.pyvideotrans.com/show/4223)、[#4358](https://bbs.pyvideotrans.com/show/4358)）。

**值得借鉴**：识别、翻译、配音各阶段都设有「暂停点，可人工校对」，交互上很朴素，但用户需要。

**不足与痛点**：按字幕行翻译，句子会被行切断，上下文靠用户调参数来补。论坛 [#4148](https://bbs.pyvideotrans.com/show/4148) 有用户问「同一段话在长视频中翻译没问题，单独截成短视频就错误连篇」，这正好说明上下文的重要性。安装和 GPU 环境问题占了高评论 issue 的大头（如 [#178](https://github.com/jianchang512/pyvideotrans/issues/178)、[#287](https://github.com/jianchang512/pyvideotrans/issues/287)）。

**对 Lectern 的意义**：这是「先切行再翻译」路线的反例，也是 Lectern 讲「为什么整句意译」时可以引用的对照。

### 3.4 OpenCreator（原 KrillinAI）

**事实**：`krillinai/KrillinAI` 会 301 跳转到 [krillinai/OpenCreator](https://github.com/krillinai/OpenCreator)。Apache-2.0，TypeScript，15,000★。README 写明「OpenCreator was formerly known as KrillinAI」。现在的定位是「open-source AI workspace & Skills for creators」，基于 Codex CLI 做 agent，视频翻译只是其中一个工作区：用 LLM 上下文做字幕分段、对齐、术语和翻译，支持双语字幕、配音、横竖屏构图；另外还有生图、生视频、小红书文案、火柴人动画等功能。

**对 Lectern 的意义**：KrillinAI 从「视频翻译工具」转型成「创作者 agent 工作台」，说明纯视频翻译作为独立产品的空间在收窄，各家都在往上层场景扩。它扩的是创作，Lectern 扩的是学习，两者不冲突。

### 3.5 沉浸式翻译（Immersive Translate）视频字幕

**事实**
- 浏览器插件，在 60 多个视频平台上显示双语字幕（含 YouTube、Netflix、Coursera、Udemy）。可以调字号、颜色、位置，可以导出 SRT，也可以上传 SRT/ASS 批量翻译（[双语字幕页](https://immersivetranslate.com/en/video/bilingual-subtitles/)）。
- **AI 字幕**（2025-05-09 发布，[官方博客](https://immersivetranslate.com/blog/ai_caption_machine_translation_no_more/)）：针对平台自动字幕断句差、机翻有「机翻味」的问题，用 LLM 智能断句，再结合上下文调整语序和措辞，字幕可下载。需要插件 1.16.5 以上，仅限 Pro，beta 阶段每月 50 个视频。
- 价格（[会员服务协议](https://immersivetranslate.com/zh-Hans/docs/MEMBERSHIP-TERMS/)，2026-08-07 更新）：Pro ¥69/月、¥588/年，高级模型 2000 万 token/月；Max ¥199/月、¥1599/年。

**值得借鉴**：「请求 AI 字幕」做成单按钮，用户不需要理解流水线。字幕样式可调。

**不足**：没有找到官方文档提到课程级术语库或可追溯标注（只有营销页一句「AI terminology libraries」，没有细节）。字幕只在播放时存在，没有逐句稿学习页，也没有复习。依赖网络和账号额度。

**对 Lectern 的意义**：对「只是想看懂」的用户来说，沉浸式翻译几乎是默认选择，门槛最低。Lectern 必须在「技术课翻得更准、术语全课一致、错误可见」和「看完之后的学习」上明显强于它，不然用户没有理由离开浏览器。

### 3.6 Language Reactor、Trancy（语言学习型字幕插件）

**Language Reactor**（原名 Language Learning with Netflix；用户写的「Language Reigma」应该就是它）：Chrome 插件，约 200 万用户、4.6 分（4.8K 评分），2026-10-19 更新到 v6.0.1。功能有 Netflix/YouTube 双语字幕、弹出词典、精确播放控制，以及导入书籍和网页后加机翻和超拟真 TTS（[Chrome Web Store](https://chromewebstore.google.com/detail/language-reactor/hoombieeljmmljlkjmnheibnpciblicm)）。官网是前端渲染，抓不到正文；**Pro 价格和具体权益未找到一手来源**。

**Trancy**：YouTube、Netflix、HBO Max、TED、edX、Coursera 上的 AI 双语字幕，「剧场 / 阅读」两种观看模式，AI 语法分析，查词，收藏词句（[官网](https://www.trancy.org/)）。定价页（[pricing](https://www.trancy.org/pricing)）列了 Free / Premium / Premium + Advanced AI：Free 收藏 100 词、50 句；Premium 每天 40 个 YouTube AI 转写视频；Advanced AI 每天 60 个，加每月 2000 万 token。**具体金额在页面上是占位符，未取到。**

**值得借鉴**：「剧场 / 阅读」双模式，收藏句子，逐句控制播放。

**对 Lectern 的意义**：这类产品学的是语言本身（词汇、语法），Lectern 学的是用外语讲授的技术知识。重叠只在双语字幕这一层。Lectern 不要做查词和生词本，那是另一个市场。

### 3.7 YouTube 自带：自动字幕、自动翻译、Ask

- **自动字幕**（[帮助中心](https://support.google.com/youtube/answer/6373554?hl=en)）：官方原话是「quality of the captions may vary」，「might misrepresent the spoken content due to mispronunciations, accents…」。视频太长、音质差、多人重叠说话时可能根本不生成。帮助页提到「auto-translated subtitles」，但没有说明翻译机制。
- **Ask（对话式 AI）**（[帮助中心](https://support.google.com/youtube/answer/14110396?hl=en)）：登录用户可用，覆盖 Android、iOS、Web、电视，支持约 100 种语言、多个国家。能对正在看的视频提问、给出总结类提示词、推荐相关内容。对话 45 天后删除，被人工审核过的对话可能保留 3 年。**页面没有提到测验或学习功能。** 二手报道（[TechCrunch 2026-02](https://techcrunch.com/2026/02/19/youtubes-latest-experiment-brings-its-conversational-ai-tool-to-tvs/)）说它已扩展到电视端。

**对 Lectern 的意义**：这是零成本的基线。「问视频一个问题」已经免费、随处可用，所以 Lectern 的「课内 AI 讲解」**不能只是一个聊天框**，必须绑定课程术语表、逐句稿和学习者的错题历史。

### 3.8 BibiGPT

**事实**（[官方文档索引](https://docs.bibigpt.co/llms.txt)）
- 总结页有 4 个标签：总结摘要（整体 + 章节）、思维导图（Markmap / XMind）、字幕列表（点击跳转）、文章视图（原稿 / AI 改写）（[总结页面功能介绍](https://docs.bibigpt.co/getting-started/bibigpt-summary-page-features.md)）。
- **AI 对话**：基于字幕上下文追问，可联网搜索，可上传附件，会「生成批判性思考问题」（[AI 对话](https://docs.bibigpt.co/function-usage/platform-function/ai-conversation-chat-window.md)）。
- **学习面板 → PPT 关键帧提取 (Beta)**：按画面变化抽关键帧，每张图下面汇集该时段的字幕，文档原话是「适合老师投 PPT 的网课」（[PPT 关键帧提取](https://docs.bibigpt.co/function-usage/platform-function/ppt-keyframe-extraction.md)）。还有硬字幕 OCR 提取、截图关键帧分析。
- **本地隐私模式**：转写和摘要在浏览器或桌面客户端里完成，不上传，但文档自己说「精度通常低于在线处理」（[本地隐私模式](https://docs.bibigpt.co/function-usage/platform-function/local-privacy-mode.md)）。
- 功能面极广：小红书配图、抖音短视频、播客生成、PPT 生成、频道订阅、Prompt 市场，以及几十个免费在线小工具。
- 价格：订阅分 Plus、Pro 等档；原价 Plus $19.80/月（$142.56/年）、Pro $34.80/月（$250.56/年），来自 [2026-06-22 官方公告](https://bibigpt.co/blog/posts/bibigpt-newsletter-2026-06-22/)。当前价格以 [shop](https://bibigpt.co/shop) 为准，本次未能抓到。

**值得借鉴**：PPT 关键帧（再次印证启示 2）；AI 对话里「生成批判性思考问题」。

**不足（从 Lectern 的视角）**：核心是「总结」，这正是 Lectern README 引用 Dunlosky 等人（2013）判定为低效用的学习手段。功能堆叠严重（文档里专门有一篇「标签栏交互优化」来解决「功能繁多导致的信息过载」）。文档索引里**没有闪卡、间隔复习类功能**（检索「闪卡 / 复习 / Anki / 测验」无匹配）。

**对 Lectern 的意义**：继续坚持反 BibiGPT 的定位，但要注意 BibiGPT 已经开始往「学习面板」方向延伸，Lectern 需要靠深度（复习闭环、翻译可信度）拉开差距，而不是靠功能数量。

### 3.9 NoteGPT、Glasp、Eightify

- **NoteGPT**（[定价](https://notegpt.io/pricing)）：Pro $9.99/月、Unlimited $29/月、Max $99/月。有字幕的 YouTube 视频处理不限量，无字幕视频每个上限 120 到 210 分钟；含总结、思维导图、翻译、AI 对话、声音克隆。闪卡和测验是独立的小工具，定价页没有把它们列为套餐权益。
- **Glasp YouTube Summary**（[官网](https://glasp.co/youtube-summary)）：转写侧栏带可点时间戳，一键复制；可以对转写逐行划线、加笔记，导出到 Notion、Obsidian、Roam 或 Markdown/HTML/CSV/JSON。免费版每 7 天 3 次总结，付费从 $15/月起。
- **Eightify**：官网和定价页都被 Cloudflare 拦截，**未找到一手来源**。

**值得借鉴**：Glasp 的「对转写划线 + 多格式导出」是很轻的数据所有权设计。

### 3.10 NotebookLM（帮助中心现标为 Gemini Notebook）

**事实**
- 2024-09-26 开始支持 YouTube 和音频来源，引用直接链接到视频转写，NotebookLM 内嵌播放器（[Google 博客](https://blog.google/technology/ai/notebooklm-audio-video-sources/)）。
- YouTube 来源**只导入转写**：视频必须公开、有字幕（上传或自动生成均可），上传不满 72 小时的可能导入不了，字幕超过 50 万词才受限（[帮助中心：Add or discover new sources](https://support.google.com/gemininotebook/answer/16215270?hl=en&co=GENIE.Platform%3DDesktop)）。
- 2025-09-08 上线**闪卡和测验**（可以指定主题和难度，「explain」会解释为什么答错并附引用）、Learning Guide（导师式对话）、多种 Audio Overview（[Google 博客](https://blog.google/technology/google-labs/notebooklm-student-features/)）。Studio 里还有 Video Overview、报告、思维导图、信息图、幻灯片（[帮助中心](https://support.google.com/notebooklm/answer/16206563?hl=en)）。
- **官方材料没有提到间隔复习。**

**值得借鉴**：答错后给出带引用的解释；Learning Guide 的苏格拉底式追问；所有输出都「以资料为依据」并带引用。

**不足（对 Lectern 的用户）**：视频的质量上限就是 YouTube 字幕质量（自动字幕的问题直接传下来）；不做翻译和逐句对照；没有间隔复习调度；数据在云端。

**对 Lectern 的意义**：这是「学习闭环」方向最强的通用对手，而且免费。Lectern 不应该复刻它的「生成闪卡」，而应该做它做不到的两件事：**在视频原时刻嵌入检查点**，以及**按 FSRS 长期调度复习**。

### 3.11 Readwise Reader、Ghostreader、Readwise 复习

**事实**
- Reader 处理 YouTube 时：优先用创作者上传的字幕，否则用自动字幕（官方说自动字幕「often have a lot of syntax and formatting issues」），可以切换到「enhanced transcript」。视频旁边是**时间同步转写**，自动滚动，`shift+enter` 关闭，`cmd/ctrl+enter` 重新同步。边看边划线，点划线可跳回视频（[Reader 视频 FAQ](https://docs.readwise.io/reader/docs/faqs/videos)）。
- Ghostreader：总结、查词和术语、翻译、文档内对话、自定义 prompt（有变量和子程序参考）、全库检索并附引用（[Ghostreader 概览](https://docs.readwise.io/reader/guides/ghostreader/overview)）。
- Readwise 复习：Daily Review + 频率调节；Mastery 闪卡用的是**基于回忆概率和半衰期的衰减算法**（新卡半衰期 7、14 或 28 天，回忆概率降到 50% 以下才重新出现），不是固定日期（[复习 FAQ](https://docs.readwise.io/readwise/docs/faqs/reviewing-highlights)）。
- 价格：Full Readwise $9.99/月，Reader only $7.99/月，Highlights only $7.99/月，均按年付；试用 30 天（[定价](https://readwise.io/pricing)）。

**值得借鉴**：「划线 → 进入复习池 → 按频率调节回顾」这一闭环是 Lectern 愿景中「Readwise」那一半的标杆；划线可以跳回视频；enhanced transcript 和原转写并存。

**不足**：视频转写不做翻译（只能在原视频已有的字幕语言里选）；复习对象是「划线」本身，而不是概念或题目。

**对 Lectern 的意义**：Lectern 的「句子级笔记 → 复习」可以直接借用这个交互模型，再加上中文意译和课程术语。

### 3.12 ElevenReader

[官网](https://elevenreader.io/)：导入 PDF、DOCX、EPUB、Markdown、TXT、网页链接或拍照文字；1000+ 音色，90+ 种语言；有声书 20 万+。Free 每月 10 小时 TTS；Ultra $11/月或 $99/年，不限量，支持离线、角色配音、自定义音色。**官网没有提到翻译、AI 问答或摘要**；GenFM 等功能未找到一手来源。

**对 Lectern 的意义**：TTS 的音色和体验已经被 ElevenLabs 这一级别的公司做到很高。Lectern 做中文配音没有任何优势，学习价值也有限（听中文配音反而会削弱对原术语的接触）。

### 3.13 LingQ

[官网](https://www.lingq.com/en/)：从 YouTube、Netflix、播客、书籍、文章导入内容（有导入插件），点词查义，标记生词并「help you review and learn them over time」，有进度统计。Premium 价格首页没有列出。**首页没有写明它的 SRS 算法。**

**对 Lectern 的意义**：「导入任意材料 → 统一成课程 → 跟踪掌握度」的产品形态值得参考（对应 Lectern 的「学习者模型」），但 LingQ 跟踪的单位是「词」，Lectern 应该是「概念」。

### 3.14 Anki / FSRS 生态

[Anki 手册：Deck Options](https://docs.ankiweb.net/deck-options.html)：FSRS 是替代旧版 SM-2 的调度算法，可设目标保留率（默认 90%，建议不超过 97%），点 **Optimize** 就能用自己的复习历史拟合参数（需要几百次复习，大约每月优化一次）。Anki 23.10+、AnkiMobile 23.10+、AnkiWeb、AnkiDroid 2.17+ 都支持。FSRS 有开源实现（open-spaced-repetition 组织下的 py-fsrs、ts-fsrs 等；本次因 API 限流没有取到 star 数）。

**对 Lectern 的意义**：自己实现 FSRS 调度的成本很低（有现成库），但**生态在 Anki**。最务实的做法是：Lectern 内部用 FSRS 做调度，同时支持导出 `.apkg`，或者通过 AnkiConnect 同步，不要把用户的复习锁死在 Lectern 里。

### 3.15 Coursera Coach

- 2024-06 的官方博客说：Coach 可以随时回答问题、分步骤讲解难点；「Help me practice」会在正式测评前用追问方式练习并给出反馈；当时是 beta，只对部分学员开放（[Coursera 博客](https://blog.coursera.org/coursera-coach-leveraging-genai-to-empower-learners)）。
- 2025-09-09：5,600 门课程提供最多 26 种语言，计划年底把 AI 配音扩展到约 1,000 门课、5 种语言（[Coursera 博客](https://blog.coursera.org/new-ai-powered-innovations-on-coursera)）。
- 二手说法「使用 Coach 的学员首次通过测验的概率高 9.5%」只在搜索摘要中出现，**未能打开对应的一手页面核实**。

**对 Lectern 的意义**：「课内 AI 讲解 + 练习反馈」已经被平台方做成标配，但只能在它自己的课程里用。Lectern 可以把类似体验带到 YouTube 上的公开课（CMU、Stanford、MIT 等），这是平台方不会去做的。

### 3.16 Snipd

[官网](https://www.snipd.com/)：在播客里三击耳机就能保存一个「snip」（含转写和 AI 总结）；有带说话人识别的全文转写、AI 章节、单集问答；可导出到 Notion、Readwise、Obsidian 或 Markdown。价格首页没有列出。

**值得借鉴**：**「零打断地标记当前时刻」**。Lectern 的学习页可以加一个快捷键，标记「这里没懂」或「这里重要」，自动带上当前句子和时间戳，进入复习池或「待 AI 讲解」队列。

---

## 4. 横向对比

### 4.1 翻译质量策略

| 产品 | 翻译单元 | 上下文 | 术语 | 直译 / 意译 | 可追溯性 |
|---|---|---|---|---|---|
| **Lectern** | 整句（先翻后切段，ADR 0002） | 周围句子 + 全课术语 | **课程级 + 全局**术语表，确认过的不覆盖 | draft → review，意译，去翻译腔 | 纠错保留原文，改写附理由，可疑句标出 |
| VideoLingo | NLP + LLM 切出的句子，600 字符分块 | 前 3 行 / 后 2 行 + 主题摘要 | 单视频：自定义 xlsx + AI 抽取 | 直译 → 反思 → 意译（可选） | 中间 JSON 和 gpt_log 可查，不在 UI 中呈现 |
| course2md | 自然段（20 段 / 1500 字符一批） | 批内 | 无术语表；**视觉辅助用幻灯片纠正术语** | 未说明（附在校对后） | 校对保留 `raw` |
| pyVideoTrans | SRT 行 | 可选「发送完整字幕」，每批行数自调 | 未找到 | 未说明 | 各阶段可暂停人工改 |
| 沉浸式翻译 AI 字幕 | LLM 智能断句 | 结合上下文 | 只有营销页一句「AI terminology libraries」 | 宣称去机翻味 | 未找到 |
| YouTube 自动翻译 | 字幕条 | 未公开 | 无 | 机器翻译 | 无 |

结论：**「整句 + 上下文 + 意译」已经是行业共识**，Lectern 在这方面的领先是暂时的。可以持续的差异有三条：(a) 术语表跨视频、跨课程复用；(b) 机器修改全部可见并可复核；(c) 用课件画面辅助纠错（目前只有 course2md 做了）。

### 4.2 学习闭环（看 → 理解 → 提取 → 复习）

| 产品 | 看 | 理解 | 提取（主动回忆） | 复习（调度） |
|---|---|---|---|---|
| Lectern（现状） | 双语学习页，点句跳转，逐词高亮 | 术语表、章节 | 无 | 无 |
| BibiGPT / NoteGPT | 有 | 总结、导图、AI 对话 | 弱（NoteGPT 有独立的闪卡工具） | 无 |
| NotebookLM | 内嵌播放器 | 对话、Learning Guide、Overviews | **闪卡 + 测验 + 带引用的解释** | 官方未提 |
| Readwise | 视频 + 同步转写 | Ghostreader | 划线 → Mastery 闪卡 | **半衰期衰减算法** |
| Coursera Coach | 平台内 | 课内答疑 | Help me practice | 未找到 |
| Anki | 无 | 无 | 卡片 | **FSRS** |
| course2md | 截图 + 文字稿 | 总结 | 无 | 无 |

空白：**没有一家把四步都做全，并且回链到视频原时刻。**

### 4.3 本地 vs 云

- 完全本地可跑：course2md（AI 可选）、VideoLingo（Ollama 本地 LLM 可行，但 32B 以下 JSON 不稳，见 #202）、pyVideoTrans、Lectern（ASR 本地，LLM 走 API）。
- 云为主但加了本地选项：BibiGPT 本地隐私模式（官方承认精度更低）。
- 纯云：沉浸式翻译 AI 字幕、NotebookLM、Readwise、NoteGPT、YouTube Ask。

### 4.4 成本（用户侧）

- Lectern：README 写的是约 ¥1–2 / 30 分钟课（DeepSeek）+ 本地算力，没有订阅费。
- 沉浸式翻译 Pro ¥588/年（AI 字幕每月 50 个视频）；BibiGPT Plus 原价 $142.56/年；Readwise Full 约 $120/年；NoteGPT Pro 约 $108/年；NotebookLM 免费档可用。
- 对「一学期一门课约 25 节、每节 80 分钟」的用户来说，Lectern 的边际成本远低于订阅制，这是一个可以明确对外讲的卖点。

### 4.5 内容来源

- Lectern：yt-dlp（YouTube、Bilibili 等大多数站点）+ 本地文件，只用人工字幕。
- course2md：YouTube、Bilibili、本地，支持登录 Bilibili 和读取浏览器 cookie。
- NotebookLM：PDF、Docs、网页、YouTube（仅转写）、音频等。
- Readwise Reader：文章、PDF、EPUB、RSS、YouTube、X 线程。
- Lectern 的路线图（英文文章）如果要做，需要对标的是 Readwise Reader 和沉浸式翻译，而不是视频类工具。

### 4.6 导出与数据所有权

| 产品 | 数据位置 | 导出 |
|---|---|---|
| Lectern | 本地文件，`content.json` 是真相源 | 独立学习页 HTML、烧录视频、ASS/SRT、Obsidian 友好的 `notes.md` |
| course2md | 本地笔记库 | `course.md` + 截图、HTML、zip、JSON |
| Glasp | 云 | Notion/Obsidian/Roam、MD/HTML/CSV/JSON |
| Snipd | 云 | Notion/Readwise/Obsidian/Markdown |
| BibiGPT | 云（可选本地） | Notion、XMind、SRT/TXT/PDF 等 |
| NotebookLM | 云 | 分享链接（导出能力未核实） |

Lectern 在数据所有权上已经处于第一梯队。下一步是让**复习数据**（FSRS 状态、错题记录）同样落在本地文件里并且可导出。

---

## 5. 市场空白与 Lectern 的差异化定位

**空白**：面向读中文的工程师，**以「一门外语技术课」为单位**，提供：
1. 每句都可信的中英对照（课程级术语一致，机器修改可见）；
2. 课件画面和讲解对齐；
3. 在视频原时刻出现的检查点题，答错后回链到讲解那一秒；
4. 按概念做 FSRS 长期复习，数据在本地。

现有产品都只覆盖其中一两项：沉浸式翻译和 VideoLingo 覆盖 1 的一部分；course2md 和 BibiGPT 覆盖 2；NotebookLM 和 Coursera Coach 覆盖 3 的一半（不在原时刻，也没有 FSRS）；Anki 和 Readwise 覆盖 4，但没有内容来源。

**建议的定位表述**：「把一门外语技术课变成你真正学会的课：可信的双语逐句稿，加上在原视频时刻上的练习和复习。」

**路线图逐项评估**

| 路线图项 | 竞争状况 | 判断 |
|---|---|---|
| 课内 AI 讲解 / 对话 | **已被做烂**：YouTube Ask（免费）、BibiGPT、NotebookLM、Coursera Coach、Ghostreader | 只有在**有约束**时才有意义：绑定当前句子和前后文、课程术语表、学习者错题；回答以逐句稿为依据并能跳转。通用聊天框不要做。 |
| 检索练习 + FSRS 间隔复习 | **有空间**：NotebookLM 有题但官方没提调度；Readwise 有调度但对象是划线；Anki 有 FSRS 但没有内容 | **最高优先级**。差异点：题目锚定在视频时间点上；复习时可以回看原片段；复习状态存本地，可导出到 Anki。 |
| 英文文章双语阅读 | **已被做烂**：沉浸式翻译、Readwise Reader + Ghostreader | 低优先级。只有作为「同一门课的补充阅读」并且共享术语表和复习池时才值得做。 |
| TTS / 中文配音 | **已被做烂**：VideoLingo、pyVideoTrans、OpenCreator、ElevenReader、Coursera AI 配音 | 低优先级，学习价值也存疑（会削弱对英文术语的接触）。建议不做，或只做「听英文原句」这种辅助功能。 |
| 学习者模型 | **有空间**：LingQ 按「词」跟踪，Readwise 按「划线」跟踪，没有一家按「技术概念」跟踪 | 中长期。可以从「术语表条目 = 概念节点」起步，复用现有的术语表数据结构。 |
| 课件关键帧（新增建议） | course2md、BibiGPT 已经有 | **高优先级，因为成本低**。它既是学习页的一个视图，又能输入给纠错阶段做视觉辅助。 |

---

## 6. 建议

### 6.1 借鉴清单（按价值和成本排序）

| # | 借鉴项 | 来源 | 价值 | 成本 | 说明 |
|---|---|---|---|---|---|
| 1 | **幻灯片关键帧抽取**（SSIM + 稳定检测），作为学习页的「课件」轨 | course2md、BibiGPT | 高 | 低到中 | ffmpeg 采样 + SSIM 就够；关键帧跟句子时间戳对齐 |
| 2 | **视觉辅助纠错**：correct 和 terms 阶段附上当句或当段的幻灯片截图 | course2md #5 | 高 | 中 | 直接弥补 ADR 0003 的短板；需要支持视觉的模型（DeepSeek 不支持时退回纯文本） |
| 3 | **「标记这一刻」快捷键**（没懂 / 重要），带上句子和时间戳进入队列 | Snipd、Readwise | 高 | 低 | 是后续 AI 讲解和复习的数据入口 |
| 4 | **检查点题 + FSRS**（py-fsrs / ts-fsrs），复习卡片回链到视频片段 | Anki FSRS、NotebookLM（解释错因 + 引用） | 很高 | 中到高 | 题目以逐句稿为依据，答错后展示「讲这一点的那几句」 |
| 5 | **重跑不变差 + 保留用户编辑**（原子替换，`.edited` 保留） | course2md DESIGN.md | 中 | 低 | 和 ADR 0001 一致，补上用户手改 `content.json` 的情况 |
| 6 | review 阶段固定输出「反思 / 理由」并在复核界面展示 | VideoLingo `reflect` 字段 | 中 | 低 | 让「可追溯」从只覆盖改写过的句子扩展到全部句子 |
| 7 | Anki 导出（`.apkg` 或 AnkiConnect） | Anki 生态、qch7/course2md | 中 | 低 | 避免把复习锁死在 Lectern 里 |
| 8 | 划线 / 句子笔记导出到 Obsidian、Readwise | Glasp、Snipd | 中 | 低 | `notes.md` 已经有基础 |
| 9 | 模型下载先确认（名称、大小、位置），非交互时明确报错 | course2md | 低到中 | 低 | 改善首次体验 |

### 6.2 应避免的坑

1. **不要选中平台的机器翻译字幕轨或滚动式自动字幕**：course2md [#25](https://github.com/mizorewww/course2md/issues/25)、[#26](https://github.com/mizorewww/course2md/issues/26) 都踩过。Lectern 现在只用人工字幕，要确认 yt-dlp 的选轨逻辑会排除 `xx-en` 这类机器翻译轨，并为此加测试。
2. **小模型的结构化输出不稳**：VideoLingo [#202](https://github.com/Huanshere/VideoLingo/issues/202) 中 32B 本地模型频繁出 JSON 错误。如果以后支持本地 LLM，需要做降级策略：单批失败时保留原文、不阻断，参考 course2md「单批失败时保留原文」的做法。
3. **强制对齐在长停顿和背景音乐下会漂移**：VideoLingo [#154](https://github.com/Huanshere/VideoLingo/issues/154)。Lectern 用的是 ASR 原生词级时间戳，但仍应对「句间大间隙」做回归测试。
4. **功能堆叠**：BibiGPT 需要专门写一篇文档来治理「功能繁多导致的信息过载」。Lectern 应坚持「学会」这一条主线，拒绝做小红书图、播客生成这类与学习无关的功能。
5. **按行翻译**：pyVideoTrans 的路线导致上下文要靠用户调参数来补（论坛 [#4148](https://bbs.pyvideotrans.com/show/4148)）。Lectern 应保持 ADR 0002 的做法。
6. **聊天框式 AI 讲解**：YouTube Ask 已经免费覆盖了这个场景，没有差异化的聊天框只会增加成本。
7. **把复习数据放进云端或私有格式**：这会违背 Lectern 的本地优先承诺。FSRS 状态应和 `content.json` 一样落在本地文件里。

---

## 7. 来源列表

### GitHub（一手；star 等元数据来自 2026-12-10 的 GitHub API）
- course2md：<https://github.com/mizorewww/course2md> · [README](https://github.com/mizorewww/course2md/blob/main/readme.md) · [DESIGN.md](https://github.com/mizorewww/course2md/blob/main/docs/DESIGN.md) · [llm.rs](https://github.com/mizorewww/course2md/blob/main/crates/c2m-ai/src/llm.rs) · [v2.0.0 说明](https://github.com/mizorewww/course2md/blob/main/docs/releases/v2.0.0.md) · [v3.0.0 说明](https://github.com/mizorewww/course2md/blob/main/docs/releases/v3.0.0.md) · issues [#5](https://github.com/mizorewww/course2md/issues/5) [#25](https://github.com/mizorewww/course2md/issues/25) [#26](https://github.com/mizorewww/course2md/issues/26) [#99](https://github.com/mizorewww/course2md/issues/99) · 官网 <https://vibewatching.xyz>
- course2md 衍生：<https://github.com/evanielyforquilhinha-hub/course2md-learning> · <https://github.com/qch7/course2md>
- VideoLingo：<https://github.com/Huanshere/VideoLingo> · [README](https://github.com/Huanshere/VideoLingo/blob/main/README.md) · [_4_2_translate.py](https://github.com/Huanshere/VideoLingo/blob/main/core/_4_2_translate.py) · [translate_lines.py](https://github.com/Huanshere/VideoLingo/blob/main/core/translate_lines.py) · [prompts.py](https://github.com/Huanshere/VideoLingo/blob/main/core/prompts.py) · [_5_split_sub.py](https://github.com/Huanshere/VideoLingo/blob/main/core/_5_split_sub.py) · [_4_1_summarize.py](https://github.com/Huanshere/VideoLingo/blob/main/core/_4_1_summarize.py) · issues [#154](https://github.com/Huanshere/VideoLingo/issues/154) [#202](https://github.com/Huanshere/VideoLingo/issues/202)
- pyVideoTrans：<https://github.com/jianchang512/pyvideotrans> · [README](https://github.com/jianchang512/pyvideotrans/blob/main/README.md) · [architecture.md](https://github.com/jianchang512/pyvideotrans/blob/main/docs/architecture.md) · issues [#98](https://github.com/jianchang512/pyvideotrans/issues/98) [#178](https://github.com/jianchang512/pyvideotrans/issues/178) [#287](https://github.com/jianchang512/pyvideotrans/issues/287)
- pyVideoTrans 官方论坛（半一手，用户问答）：[#4223](https://bbs.pyvideotrans.com/show/4223) · [#4358](https://bbs.pyvideotrans.com/show/4358) · [#4148](https://bbs.pyvideotrans.com/show/4148)
- OpenCreator（原 KrillinAI）：<https://github.com/krillinai/OpenCreator>

### 官网、官方文档、官方博客（一手）
- 沉浸式翻译：[双语字幕](https://immersivetranslate.com/en/video/bilingual-subtitles/) · [AI 字幕博客](https://immersivetranslate.com/blog/ai_caption_machine_translation_no_more/) · [会员服务协议（价格）](https://immersivetranslate.com/zh-Hans/docs/MEMBERSHIP-TERMS/)
- Language Reactor：[Chrome Web Store](https://chromewebstore.google.com/detail/language-reactor/hoombieeljmmljlkjmnheibnpciblicm)
- Trancy：[官网](https://www.trancy.org/) · [定价](https://www.trancy.org/pricing)
- YouTube：[自动字幕](https://support.google.com/youtube/answer/6373554?hl=en) · [对话式 AI（Ask）](https://support.google.com/youtube/answer/14110396?hl=en)
- BibiGPT：[文档索引](https://docs.bibigpt.co/llms.txt) · [总结页面功能](https://docs.bibigpt.co/getting-started/bibigpt-summary-page-features.md) · [AI 对话](https://docs.bibigpt.co/function-usage/platform-function/ai-conversation-chat-window.md) · [PPT 关键帧提取](https://docs.bibigpt.co/function-usage/platform-function/ppt-keyframe-extraction.md) · [本地隐私模式](https://docs.bibigpt.co/function-usage/platform-function/local-privacy-mode.md) · [订阅说明](https://docs.bibigpt.co/en/getting-started/bibigpt-subscription-options-and-pricing) · [2026-06-22 公告（价格）](https://bibigpt.co/blog/posts/bibigpt-newsletter-2026-06-22/)
- NoteGPT：[定价](https://notegpt.io/pricing)
- Glasp：[YouTube Summary](https://glasp.co/youtube-summary)
- NotebookLM / Gemini Notebook：[YouTube 与音频来源（2024-09）](https://blog.google/technology/ai/notebooklm-audio-video-sources/) · [学生功能：闪卡和测验（2025-09）](https://blog.google/technology/google-labs/notebooklm-student-features/) · [创建笔记本](https://support.google.com/notebooklm/answer/16206563?hl=en) · [添加来源](https://support.google.com/gemininotebook/answer/16215270?hl=en&co=GENIE.Platform%3DDesktop)
- Readwise：[Reader 视频 FAQ](https://docs.readwise.io/reader/docs/faqs/videos) · [Ghostreader 概览](https://docs.readwise.io/reader/guides/ghostreader/overview) · [复习 FAQ](https://docs.readwise.io/readwise/docs/faqs/reviewing-highlights) · [定价](https://readwise.io/pricing)
- ElevenReader：[官网](https://elevenreader.io/)
- LingQ：[官网](https://www.lingq.com/en/)
- Anki：[Deck Options / FSRS](https://docs.ankiweb.net/deck-options.html)
- Coursera：[Coach 博客（2024-06）](https://blog.coursera.org/coursera-coach-leveraging-genai-to-empower-learners) · [AI 创新（2025-09）](https://blog.coursera.org/new-ai-powered-innovations-on-coursera)
- Snipd：[官网](https://www.snipd.com/)

### 二手（仅作补充）
- TechCrunch，YouTube 对话式 AI 扩展到电视（2026-02）：<https://techcrunch.com/2026/02/19/youtubes-latest-experiment-brings-its-conversational-ai-tool-to-tvs/>

### 未能从一手来源确认
- Eightify 的功能和价格（官网被 Cloudflare 拦截）。
- Language Reactor Pro 的价格和权益（官网是前端渲染）。
- Trancy 各档的具体金额（定价页显示占位符）。
- BibiGPT 当前（2026-12）的实际售价（shop 页面没抓到；文中用的是 2026-06 公告里的原价）。
- NotebookLM 付费档的额度。
- ElevenReader 是否有翻译、AI 问答、GenFM。
- LingQ 的 SRS 算法和 Premium 价格。
- Snipd 的价格。
- 「Coursera Coach 使用者首次通过测验的概率高 9.5%」这一数据。
- open-spaced-repetition 各仓库的 star 数（GitHub API 限流）。
- 沉浸式翻译 AI 字幕是否支持用户术语库。
