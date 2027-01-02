# 📄 Paper Audit - 耿同学版学术论文自动审查工具

> 面向公开发表文献的第三方增强审查工具，融合 MinerU OCR、在线文献核验、图像检测与 LLM 语义分析，一键生成可复核的专业审查报告。

<div align="center">
<img src="https://img.shields.io/badge/python-3.10+-blue.svg">
<img src="https://img.shields.io/badge/license-MIT-green.svg">
<img src="https://img.shields.io/badge/API-MinerU/Mimo-orange.svg">
</div>

---

## ✨ 核心特性
### 🎯 检测体系（耿同学标准）
融合3大开源项目的核心检测逻辑：
- ✅ [wooly99/geng-academic-fraud-detector](https://github.com/wooly99/geng-academic-fraud-detector) 耿同学六式检测
- ✅ [NeoSpecies/AcademicIntegrityHunter](https://github.com/NeoSpecies/AcademicIntegrityHunter) 本地统计算法（Benford分布校验、p值异常检测、数字自洽性分析）
- ✅ [jingshouyan/academic-integrity-geng](https://github.com/jingshouyan/academic-integrity-geng) 五维审查体系

### 🔧 技术特性
- 📁 **目录级综合审查**：传入论文目录，自动识别PDF/Word/Excel/补充材料/原始数据，跨文件交叉验证
- 🧩 **跨文件一致性审查**：对正文、补充材料和数据表中的样本量、分组标签、补充图表编号做确定性比对，输出可复核证据而非不端结论
- 📝 **MinerU PDF解析**：公开文献审查默认使用 MinerU 将原生PDF/扫描件/图片PDF转Markdown，保留表格、公式、图片标注
- 📚 **参考文献在线核验**：DOI优先，联合Crossref/OpenAlex/PubMed检索引用真实性与题名/年份一致性
- 🖼️ **图像多路审查**：收集MinerU提取图片，执行轻量合理性筛查、图像语义分析，并自动调用 imagedetector.com 子工具记录AI概率
- 📚 **长论文冗余审查**：智能分块（默认4096字符/块+512字符重叠）+ 多块结果合并，并标注LLM覆盖率
- ⚡ **第三方增强 + 轻量统计**：MinerU/LLM/在线核验/图像检测为正式审查主路径，本地统计检测作为轻量线索
- 📊 **结构化输出**：Claude风格HTML报告 + Markdown报告 + 原始JSON结果导出 + 图像AI复核清单
- 🌐 **HTML联动操作**：报告生成后默认自动打开HTML，并自动启动本机动作服务；可在报告中一键生成 PubPeer Comment 或期刊 Letter 草稿
- 🧠 **社区驱动知识库**：内置12+种从PubPeer典型案例汇总的造假检测模式，支持社区贡献自动更新

---

## 🚀 快速开始
### 1. 安装依赖
```bash
pip install -r requirements.txt
```

<details>
<summary>📋 依赖详情</summary>

| 依赖 | 用途 | 必需 |
|------|------|------|
| Python ≥ 3.10 | 运行环境 | ✅ 必需 |
| python-docx ≥ 0.8.11 | 读取Word文档(.docx) | 📄 Word文件/目录审查需要 |
| openpyxl ≥ 3.1.0 | 读取Excel表格(.xlsx/.xlsm) | 📁 目录审查时需要 |
| lxml ≥ 4.9.0 | python-docx的XML解析依赖 | 📁 目录审查时需要 |
| requests ≥ 2.28.0 | LLM/MinerU/文献数据库/图像语义分析请求 | ✅ 必需 |
| pymupdf ≥ 1.24.0 | PDF内嵌图片提取 | 🖼️ 图像检测需要 |
| pillow ≥ 10.0.0 | 图片尺寸、空白、噪声和图像语义分析前压缩预处理 | 🖼️ 图像检测需要 |

> 💡 建议直接使用 `pip install -r requirements.txt`，以启用文献在线检索、图像检测和多格式目录审查的完整流程。

</details>

### 2. 配置API Key
本工具支持所有**OpenAI兼容LLM**（OpenAI/DeepSeek/通义千问/豆包等第三方或托管模型），采用外部配置文件避免泄露密钥：
```bash
# 复制配置模板
cp config.example.py config.py
```
编辑`config.py`填写你的配置：
#### LLM配置（必填，支持所有OpenAI兼容API）
```python
# 示例1: OpenAI官方
LLM_API_KEY = "sk-xxxxxx"
LLM_API_URL = "https://api.openai.com/v1/chat/completions"
LLM_MODEL = "gpt-3.5-turbo"

# 示例2: DeepSeek
# LLM_API_KEY = "sk-xxxxxx"
# LLM_API_URL = "https://api.deepseek.com/v1/chat/completions"
# LLM_MODEL = "deepseek-chat"

```
#### MinerU配置（正式审查必填）
正式审查默认依赖 MinerU。到[MinerU官网](https://mineru.net/apiManage/docs)获取Token填写：
```python
MINERU_TOKEN = "你的MinerU Token"
```
#### 图像语义分析配置
用于对MinerU/PDF提取出的图片做语义理解。可填写任意 OpenAI-compatible 多模态模型；下面只是一个模型示例。密钥只放在本地 `config.py` 或环境变量 `IMAGE_SEMANTIC_API_KEY`，不要写入报告或提交仓库。
```python
IMAGE_SEMANTIC_API_KEY = "你的图像语义分析 API Key"
IMAGE_SEMANTIC_API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
IMAGE_SEMANTIC_MODEL = "your-multimodal-model"
```

### 3. 运行检测
#### 图形界面（推荐给桌面用户）
```bash
# 从源码目录启动本机 GUI
python paper_audit.py --gui

# 如果已通过 pip 安装，也可以直接启动
veritas-gui
```

GUI 使用方式：
- 点击“选择文件”审查单个 PDF/Word/表格/文本文件，或点击“选择目录”审查整篇论文项目目录。
- 点击“选择输出目录”后，报告会写入该目录下的 `audit_report.audit.html`、`audit_report.audit.md`、`audit_report.audit.json`；范围受限或失败时分别写入 `.limited.*` 或 `.failed.*`。
- GUI 会显示配置状态、运行日志、报告类型、风险级别和摘要。
- 如果 LLM 未配置，可在左侧能力栏点击“LLM 设置”填写 API Key、API URL 和模型名；设置会写入本地 `config.py`，下次打开 GUI 会自动加载。
- 审查成功后默认自动打开 HTML 报告；也可以取消“完成后自动打开 HTML 报告”，完成后手动点击“打开 HTML / Markdown / JSON / 输出目录”。
- 审查成功后可直接点击“写 PubPeer”或“写 Letter”，GUI 会复用报告 JSON 中的审查证据生成草稿，并保存到本次运行工作区的 `followups/`。
- 要查看最新版，点“读取草稿”，选择类型和语言。桌面端会从磁盘重新读取，并在预览区显示正文，无需再次调用模型。
- 要查看旧稿，在“读取草稿”里选“历史版本 · 中文”或“历史版本 · English”，选中备份后按回车或点“只读预览”。
- “取消”只终止当前运行；下次重跑仍可复用断点续作缓存。“从头重跑”会清空断点缓存后重新执行。

#### 本地 Web 工作台与重跑

在源码目录运行 `python paper_audit.py --serve-web`，安装后可运行 `paper-audit --serve-web`。默认地址为 `http://127.0.0.1:8765`。工作台在本机运行，审查时启用的外部服务可能收到文稿、图片或检索信息。

- 审查中可以刷新网页。重连时服务器保留最近 2,000 行，错过更早的内容会显示缺失行数。历史记录保存失败时请按本次输出路径查找报告。
- 修改正文、增删补充材料或更换 MinerU 识别语言后，受影响的提取缓存会失效。升级后首次运行可能重新提取并产生服务费用。
- 网络中断后可直接重跑。文献和资源核验会重新尝试出错项。需要全面重新核验时使用 `--fresh`。
- `--llm-cache-only` 仅限制文本模型。PDF 提取、图像与在线核验仍可能联网。它不能与会清空缓存的 `--fresh` 同用。

#### 命令行
```bash
# 🆕 新功能：审查整个论文项目目录（自动识别主论文/补充材料/原始数据/表格，跨文件交叉验证）
python paper_audit.py ./my_paper_project/

# 推荐：单个PDF文件MinerU解析 + 完整检测
python paper_audit.py your_paper.pdf

# 自定义输出
python paper_audit.py your_paper.pdf -o report.md --json

# 断点续跑：默认启用。失败后直接重跑同一命令，会复用文本提取、参考文献、LLM分块和图片检测缓存
python paper_audit.py ./my_paper_project/ -o full_risk_from_scratch --json

# 从头重跑：清空该输入的断点缓存后重新执行
python paper_audit.py ./my_paper_project/ -o full_risk_from_scratch --json --fresh

# CI/服务器/批处理：生成报告但不打开浏览器，也不自动启动HTML动作服务
python paper_audit.py ./my_paper_project/ -o full_risk_from_scratch --json --no-open

# 调试/范围受限：控制在线文献核验数量（产物不应视为完整审查）
python paper_audit.py ./my_paper_project/ --reference-online-limit 80

# 调试/范围受限：提高图片语义理解与AI概率自动检测数量上限
python paper_audit.py ./my_paper_project/ --image-semantic-limit 20 --image-detector-limit 20

# 更新欺诈模式知识库（从PubPeer评论/造假案例文本中提取新检测模式）
python paper_audit.py --update-patterns pubpeer_comments.txt
```

图像语义分析断点续跑：
- 默认启用断点续跑；不要加 `--no-resume`。
- 每完成一张图片的图像语义分析，都会立即写入断点缓存，避免中断后重跑已完成图片。
- 可见缓存文件会写到输出目录：`image_semantic_cache.json`；隐藏断点缓存仍保留在 `.<输出stem>.paper_audit_resume/image_semantic_cache.json`。
- 续跑时会合并可见缓存和隐藏断点缓存；切换图像语义分析的 API endpoint、模型或缓存版本后，不会复用旧服务的语义结果。
- 如果要强制重跑全部图片语义分析，使用 `--fresh` 清空断点缓存。

### 4. HTML报告与后续草稿生成
正常审查完成后会写入正式产物目录：
- `*.audit.md` / `*.audit.html`：完整审查；加 `--json` 时同时写入 `*.audit.json`
- `*.limited.md` / `*.limited.html`：范围受限审查；加 `--json` 时同时写入 `*.limited.json`
- `*.failed.md` / `*.failed.html` / `*.failed.json`：失败诊断始终写入三类产物，便于定位失败能力和断点续跑命令
- 目录审查会在 Markdown/HTML/JSON 中加入“跨文件一致性审查”，单文件输入或缺少补充材料时会显示跳过原因。

默认行为：
- 审查成功生成HTML后，会自动打开浏览器查看报告。
- 打开HTML前，程序会自动启动或复用本机动作服务：`http://127.0.0.1:8765`。
- HTML里的“生成 PubPeer Comment”和“生成期刊 Letter”按钮会直接调用该本机服务生成草稿，不需要再手动运行额外脚本。
- 生成前需要确认或修改文章标题、期刊、作者、DOI、年份，选择语言、语气和写入草稿的证据，并勾选人工复核确认。
- PubPeer Comment 和期刊 Letter 支持中文/英文；语气支持保守、标准、强硬，默认保守。
- 报告中的高风险证据会默认勾选；也可以补充“自定义关注点”，这类内容会标记为用户补充而不是自动检测结论。
- 动作服务只监听 `127.0.0.1`，用于本机浏览器和本机Python进程通信；草稿仍由你在 `config.py` 中配置的LLM生成，使用前必须人工核对证据和措辞。

每次审查的草稿独立保存在 `.paper_audit_runs/<运行 ID>/followups/`。审查单文件时，工作区位于文件所在目录。审查整个项目时，工作区位于项目目录。使用 `-o` 指定报告路径不会改变草稿位置。保留对应工作区，才能从历史报告重新加载草稿。

**找回旧稿**　新版 HTML 报告中，选好语言后展开“历史版本 · 只读预览”，按时间、类型和来源选择备份。最新备份排在前面。桌面端也能通过“读取草稿”查看历史。两端都只在选中版本后读取正文，无需调用模型。网页预览区和当前编辑框分开，预览不会替换正在编辑的内容。需要继续修改旧稿时，请先复制到单独的文件。

同一次审查中，重新生成同类型、同语言的草稿时，程序会先将内容有变化的原稿备份到 `followups/history/`。生成提示和 `followup_generation_log.json` 中的 `previous_draft_path` 指向磁盘原稿，包含外部编辑器已保存的修改。内容相同的重试不会重复备份。日志缺失或损坏时，使用原文件名的备份仍可预览，来源显示为“来源未知”。

在新版 HTML 报告中直接修改已生成或已载入的正文，重新生成同一份草稿时，程序还会保留与新稿不同的网页修改稿。提示和日志中的 `edited_draft_path` 指向这份备份。修改稿仅用于本机保存，不会加入模型提示词。关闭或刷新网页前请自行保存修改。旧 HTML 仍使用生成时嵌入的脚本，使用新版功能前请重启旧的本机动作服务。

点击网页“已生成”下的草稿按钮可以重新读取磁盘上的最新版。备份或保存失败时，程序会报错并保留原稿。若程序在保存中途退出，下次打开或保存草稿时会自动检查上次写入是否完成，回退未完成的身份和日志更新。若提示恢复冲突，请保留提示中的 `.followup-pending/` 目录和现有文件，核对其中的备份。若文章身份文件或生成日志已损坏，程序会在调用模型前停止，请先保留并修复该文件。

```text
followups/
  history/
  article_identity.json
  pubpeer_comment.zh.md
  pubpeer_comment.en.md
  journal_letter.zh.md
  journal_letter.en.md
  followup_generation_log.json
```

重新打开旧HTML时，只要本机动作服务正在运行，页面会尝试读取已有 `followups/` 文件并回填已生成草稿。
`*.failed.*` 失败诊断报告不允许生成 PubPeer Comment 或期刊 Letter；`*.limited.*` 范围受限报告可生成草稿，但提示词会要求写明审查范围限制。

旧HTML报告的边界：
- 如果审查脚本正常运行结束，后台动作服务通常会继续存在；之后单独打开同一份HTML，按钮仍可直接生成草稿。
- 如果电脑重启、动作服务被手动结束、端口被占用，或服务异常退出，浏览器里的静态HTML不能自行启动本地Python脚本；此时页面会提示服务地址和可复制启动命令。
- 兜底方式是重新启动动作服务：
```bash
python paper_audit.py --serve-report-actions
```
- 如果 `8765` 端口被占用，可以在生成报告时指定端口，HTML会记录该端口：
```bash
python paper_audit.py ./my_paper_project/ --report-actions-port 8876
```
- 使用 `--no-open` 时会跳过自动打开HTML，也不会自动启动HTML动作服务，适合CI、远程服务器和批处理。

Word文件输入：
- 可以直接传入 `.docx` 文件，例如 `python paper_audit.py manuscript.docx --json`。
- 旧版二进制 `.doc` 暂不直接解析；请先用 Word/WPS/LibreOffice 另存为 `.docx`，或导出为 PDF 后再审查。

### 5. Test_paper HTML 演示
如果你把 `Test_paper/` 当作样例目录，推荐按下面流程验证 HTML 联动：
1. 重新生成报告：
```bash
python paper_audit.py Test_paper -o full_risk_from_scratch --json
```
2. 打开生成后的 `Test_paper/full_risk_from_scratch.audit.html`。
3. 在草稿区确认文章身份，选择 `中文` 或 `English`、语气和证据项。
4. 勾选人工复核确认后，点击 `生成 PubPeer Comment` 或 `生成期刊 Letter`。
5. 检查 `Test_paper/.paper_audit_runs/<运行 ID>/followups/` 中自动保存的 Markdown 和 JSON 产物。
6. 如果旧页面报服务未响应，按页面提示运行 `python paper_audit.py --serve-report-actions --report-actions-port 8765`，再刷新页面。

---

## 🤝 社区贡献知识库
本工具内置的欺诈模式知识库基于PubPeer公开案例和社区贡献构建，欢迎所有人参与共建：
1. 收集PubPeer上的公开造假案例评论/描述，保存为纯文本文件
2. 运行`--update-patterns`命令自动提取新的检测模式
3. 提交PR到本仓库，审核通过后会合并到公共知识库，所有人都能受益

---

## 📖 完整用法
```
usage: paper_audit.py [-h] [--serve-report-actions]
                      [--report-actions-port REPORT_ACTIONS_PORT]
                      [--serve-web] [--gui] [--web-port WEB_PORT]
                      [--update-patterns COMMENTS_FILE] [--mineru]
                      [--mineru-model {pipeline,vlm,MinerU-HTML}]
                      [--mineru-lang MINERU_LANG] [--no-mineru]
                      [--max-chars MAX_CHARS] [--output OUTPUT] [--json]
                      [--ai-detect] [--image-detect]
                      [--image-audit-limit IMAGE_AUDIT_LIMIT]
                      [--no-image-semantic]
                      [--image-semantic-limit IMAGE_SEMANTIC_LIMIT]
                      [--image-semantic-timeout IMAGE_SEMANTIC_TIMEOUT]
                      [--no-image-detector]
                      [--image-detector-limit IMAGE_DETECTOR_LIMIT]
                      [--image-detector-timeout IMAGE_DETECTOR_TIMEOUT]
                      [--no-reference-online]
                      [--reference-online-limit REFERENCE_ONLINE_LIMIT]
                      [--reference-timeout REFERENCE_TIMEOUT]
                      [--no-resource-online]
                      [--resource-timeout RESOURCE_TIMEOUT] [--no-resume]
                      [--fresh] [--llm-timeout LLM_TIMEOUT]
                      [--llm-retries LLM_RETRIES] [--strict-failed-chunks]
                      [--llm-cache-only] [--no-open]
                      [pdf_path]

positional arguments:
  pdf_path              待审查的文件路径或论文目录路径（更新/服务模式下无需提供）

options:
  -h, --help            show this help message and exit
  --serve-report-actions
                        启动本机HTML报告动作服务：一键生成PubPeer comment和期刊letter
  --report-actions-port REPORT_ACTIONS_PORT
                        HTML报告动作服务端口（默认8765，仅监听127.0.0.1）
  --serve-web           启动本机Web Runner工作台：通过浏览器运行审查、查看日志和打开产物
  --gui                 启动本机桌面GUI软件：选择输入、运行审查并直接打开报告产物
  --web-port WEB_PORT   Web Runner端口（默认8765，仅监听127.0.0.1）
  --update-patterns COMMENTS_FILE
                        从PubPeer评论文本文件中自动提取新的欺诈模式，更新知识库
  --mineru              使用MinerU API将PDF转为Markdown再审查（PDF默认已启用，保留该参数用于兼容旧命令）
  --mineru-model {pipeline,vlm,MinerU-HTML}
                        MinerU模型版本（默认vlm，仅Precision API生效）
  --mineru-lang MINERU_LANG
                        MinerU OCR语言（默认ch=中英，en=英文，japan=日文）
  --no-mineru           调试/范围受限：禁用MinerU；不能作为完整正式审查
  --max-chars MAX_CHARS
                        LLM分块单块最大字符数（默认4096；超过4096会自动压到4096）
  --output OUTPUT, -o OUTPUT
                        输出报告文件路径（默认输出到同目录）
  --json                同时保存原始JSON结果
  --ai-detect           开启腾讯朱雀AI文本检测：自动复制文本到剪贴板+打开检测页面
  --image-detect        兼容旧参数：图片检测已默认自动执行，不再打开网页或要求手动上传
  --image-audit-limit IMAGE_AUDIT_LIMIT
                        报告中纳入图像合理性检测的图片数量上限（默认全部；设置后为范围受限审查）
  --no-image-semantic   调试/范围受限：关闭图像语义分析；存在可检测图片时不能作为完整正式审查
  --image-semantic-limit IMAGE_SEMANTIC_LIMIT
                        调用图像语义分析的图片数量上限（默认全部；设置后为范围受限审查）
  --image-semantic-timeout IMAGE_SEMANTIC_TIMEOUT
                        单张图片图像语义分析请求超时时间秒数（默认45）
  --no-image-detector   调试/范围受限：关闭imagedetector.com自动图片AI概率检测；存在可检测图片时不能作为完整正式审查
  --image-detector-limit IMAGE_DETECTOR_LIMIT
                        自动调用imagedetector.com检测的图片数量上限（默认全部；设置后为范围受限审查）
  --image-detector-timeout IMAGE_DETECTOR_TIMEOUT
                        单张图片imagedetector自动检测超时时间秒数（默认60）
  --no-reference-online
                        调试/范围受限：关闭参考文献在线真实性检索；识别到参考文献时不能作为完整正式审查
  --reference-online-limit REFERENCE_ONLINE_LIMIT
                        参考文献在线检索条数上限（默认全部；设置后为范围受限审查）
  --reference-timeout REFERENCE_TIMEOUT
                        单个参考文献外部检索源超时时间秒数（默认10）
  --no-resource-online  调试/范围受限：关闭代码仓库与在线资源可用性校检；识别到资源时不能作为完整正式审查
  --resource-timeout RESOURCE_TIMEOUT
                        单个代码仓库/在线资源可用性请求超时时间秒数（默认10）
  --no-resume           禁用断点续作缓存，强制重新提取文本和重新LLM审查
  --fresh               运行前清空本输入的断点续作缓存，然后重新开始；默认不清空缓存并自动续跑
  --llm-timeout LLM_TIMEOUT
                        单次LLM请求超时时间秒数（默认45；不稳定网关可调小以更快跳过）
  --llm-retries LLM_RETRIES
                        每次LLM调用内部重试次数（默认1，即最多2次尝试）
  --strict-failed-chunks
                        严格模式：失败块首轮+补跑仍失败时停止生成报告
  --llm-cache-only      调试/范围受限：只复用已有成功LLM分块缓存，不再调用API；不能作为完整正式审查
  --no-open             生成报告后不自动打开HTML报告，适合CI、服务器和批处理环境
```

---

## 📊 报告示例
```
# 📄 学术论文审查报告 [耿同学标准]
**文件**: `test_paper.pdf`
**文件大小**: 3.2 MB
**提取字符数**: 23456
**提取方式**: MinerU VLM
**审查方式**: 分块审查 | 6块 | 单块上限4096字符 | 重叠512字符
**审查时间**: 2026-05-22 15:30:00

## 📊 本地统计检测结果
| 检测项 | 结果 | 状态 |
|--------|------|------|
| Benford分布偏差 | 0.123 | ✅正常 |
| p值数量/异常 | 12 / 2个>0.05 | ⚠️异常 |
| 标准差提及 | 4处 | N/A |
| 提取数字数 | 234 | - |

## 总评: 存在多处统计异常，复核优先级为中
**复核优先级**: 🟡 中
**证据风险分**: 72 / 100 (辅助排序指标，越高表示越需要优先复核)

## 🔍 逐项检查
| # | 分类 | 检查项 | 判定 |
|---|------|--------|------|
| 1 | 数据与结果 | p值未做多重比较校正 | 🚩红旗 |
| 2 | 图片与图表 | Figure 2与Figure 3背景高度相似 | ⚠️疑点 |
| 3 | 方法论 | 样本量n=12不足以支撑统计结论 | 🚩红旗 |
```

失败诊断也会写入正式产物目录，包含：
- `*.failed.md`
- `*.failed.html`
- `*.failed.json`

---

## 🧠 工作原理
```mermaid
graph TD
    A["输入路径"] --> B{"文件/目录?"}
    B -->|目录| C["递归扫描目录 → 自动分类所有文件"]
    C --> D["多格式文本提取(PDF/Word/Excel/CSV)"]
    D --> E["合并所有文件文本(带文件来源标注)"]
    B -->|单文件| F{"文件类型?"}
    F -->|PDF| G{"MinerU解析?"}
    G -->|是| H["MinerU API转Markdown"]
    G -->|否| I["范围受限/诊断提取"]
    F -->|Word .docx/Excel/CSV| J["对应格式文本提取"]
    H --> K["全文文本"]
    I --> K
    J --> K
    E --> K
    K --> L["本地统计检测"]
    L --> M["智能分块: 默认4096字符/块, 512重叠"]
    M --> N["逐块LLM语义审查"]
    N --> O["多块结果合并: 去重+风险升级"]
    O --> P["输出Markdown + HTML + 可选JSON正式产物"]
    P --> Q["自动打开HTML报告"]
    Q --> R["本机动作服务生成PubPeer Comment/期刊Letter草稿"]
```

---

## 🙏 鸣谢
本项目检测体系融合参考以下优秀开源项目：
- [wooly99/geng-academic-fraud-detector](https://github.com/wooly99/geng-academic-fraud-detector) - 耿同学六式检测框架
- [Neospecies/AcademicIntegrityHunter](https://github.com/Neospecies/AcademicIntegrityHunter) - 本地统计检测算法
- [jingshouyan/academic-integrity-geng](https://github.com/jingshouyan/academic-integrity-geng) - 五维审查体系

感谢 [LINUX DO 社区](https://linux.do/) 提供的技术交流与支持。

感谢 https://linux.do/t/topic/2177102 该吃细糠了！！这才是我们需要的回复样式！！(提示词4.0) @Eeevan

感谢 linux.do 几位佬提供 token：@Member @picpi @Rawchat

---

## ⚠️ 免责声明
本工具仅供学术研究使用，所有检测结果仅为参考，不构成任何学术不端的判定依据。请严格遵守相关法律法规和学术规范，禁止将本工具用于任何非法用途。

## 无利益冲突声明
本项目作者与维护者声明：本工具及其检测规则、示例报告和文档说明不代表任何期刊、出版机构、审稿平台、商业检测服务或第三方模型服务商的立场；除用户自行配置和承担的第三方服务调用成本外，项目本身不因特定论文、期刊、机构或服务商的检测结果获得利益。

---

## 🤝 贡献
欢迎提交Issue和PR！参考方向：
- 增加新的第三方/托管LLM Adapter
- 更多统计检测维度
- 批量检测功能
- 图形界面开发

---

## 📄 许可证
MIT License

## 🧑‍💻 二次开发仓库说明

本目录是从 Agent 临时工作区整理出的独立 Git 仓库，适合用 Cursor、VS Code、PyCharm 等工具继续开发。

- 主程序：`paper_audit.py`
- 配置模板：复制 `config.example.py` 为 `config.py`，填入自己的 OpenAI-compatible LLM / MinerU 配置。
- 请勿提交 `config.py`、`.env`、日志、审查报告和断点缓存；这些已在 `.gitignore` 中排除。
- 安装开发依赖：`python -m pip install -r requirements.txt`
- CLI 检查：`python paper_audit.py --help` 或安装后运行 `paper-audit --help`
- 语法检查：`python -m py_compile paper_audit.py`
