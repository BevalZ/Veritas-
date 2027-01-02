# Veritas 全流程可靠性复盘

基线为 [v0.1.0](https://github.com/BevalZ/Veritas-/tree/v0.1.0)。本次索引了 veritas 下的 74 个 Python 模块，核对入口、关键数据流、项目决策和原有 312 项测试。下表区分已复现的问题和需要进一步验证的风险。测试使用合成输入、模拟服务和本机 HTTP，不评价真实论文的检出率，也不代表第三方服务当前可用。

## 从输入到交付

| 环节与主要文件 | 基线表现和证据 | 本次处理或后续验收 |
| --- | --- | --- |
| 安装与配置，pyproject.toml、config.py、preflight.py | 发布时 Wheel 可在独立环境运行。测试中有路径假设，源码分发包缺少独立运行全部测试所需的 requirements.txt 和回放数据 | 建议 CI 增加安装后从空目录启动的检查，保留当前源码测试 |
| 目录扫描与提取，project_files.py、run_logging.py | 同名文件等长改写后仍复用旧正文。旧逻辑只比对路径、提取方式和版本 | 按相对路径和文件内容比对选中文档，排除运行工作区。切换 MinerU 语言时重新提取。旧缓存首次失效可能增加一次提取费用 |
| 文献，reference_online.py、reference_parsing.py | 模拟 DOI 返回只有错误标题的 HTTP 200 页面也能构造命中。同 DOI 不同题名共享验证结果 | 必须找到正文题名证据。按引用元数据区分缓存，来源故障不再同时宣称 DOI 不存在。仍需用多语言、OCR 和错配 DOI 标注集校准阈值 |
| 资源与引用，resource_availability.py、reference_audit.py | 第一次模拟断网，第二次模拟恢复，旧逻辑两次运行合计仅请求一次，重复返回错误 | 保留当次诊断，重跑时重查错误项，复用有效结果。后续应为会变化的永久阴性缓存设计过期策略 |
| 文本模型，legacy.py、run_logging.py | 单块仅缓存模式在缺失时仍调用模型，编排器也会预检模型 | 仅缓存时跳过文本模型请求。单块缺失给出明确失败诊断，成功仍属范围受限。其他外部服务开关独立 |
| 图像与第三方调用，image_audit_builder.py、external_timeout.py | 已有逐图缓存和失败重试。额外的信号超时只在支持 SIGALRM 的主线程生效 | 待测非主线程和 Windows 的长时间无响应。以可取消的进程级时间上限验证，不把超时计作阴性 |
| 统计、跨文件与证据链，local_analysis.py、cross_file_consistency.py、evidence_chain.py、risk_rules.py | 两个合成回放分别覆盖低风险与高风险，未覆盖跨语言误报、单位换算或表格 OCR 误差 | 未调整评分规则。优先补相同数值不同单位和不同队列的反例，用人工标签核对复核建议 |
| 任务生命周期，legacy.py、web_runner.py | 第 2,001 行无法增量读取。历史路径不可写时尚未创建子进程就已占用运行名额 | 以累计行数为游标，落后读者显式看到缺口。终态补读末行。历史写入失败提示一次并继续运行 |
| 报告、诊断与历史，legacy.py、workspace.py | 在同一输出前缀下，先前的完整报告能遮蔽新失败诊断 | 发布终态时仅关联本次新增或变化且类型相符的文件。新记录根据本轮生成的报告清单绑定独立副本，旧历史未回填 |
| 后续草稿，followups.py、report_action_service.py | 已有人工确认和失败报告拦截。多次写入复用同一语言和类型文件名 | 新报告按运行隔离草稿、文章身份和生成日志。同一运行内再次生成时，会先保留内容不同的磁盘原稿 |

## GitHub 对照和取舍

按论文审查、引用核验、批量文档处理和断点恢复检索公开项目，阅读项目说明及已有致谢中的来源。以下是有代表性的样本，未穷举所有仓库，也没有复制实现。

| 参考项目 | 对 Veritas 的启发 |
| --- | --- |
| [refaudit](https://github.com/uw-share-lab/refaudit) | 区分来源不可用和元数据冲突。采用失败不固化、下次重新核验的处理 |
| [RefChecker](https://github.com/markrussinovich/refchecker) | 核对引用与来源元数据。对 DOI 异常页面和同 DOI 改题名增加反例 |
| [OpenReviewer](https://github.com/AliManjotho/open-reviewer) | 分项检查后汇总审查发现。保留现有证据链，下一步可把各环节已核验数和失败数集中展示 |
| [olmOCR](https://github.com/allenai/olmocr) 与 [Docling](https://github.com/docling-project/docling) | 参考可重试的处理单元与独立文档转换边界。先修复输入变化后复用旧提取的问题，保留现有服务选择 |
| [Redis Streams](https://github.com/redis/docs/blob/main/content/commands/xrange.md) | 参考从最后一次已读位置继续读取的做法。使用内存计数器，不引入 Redis 依赖 |
| [geng-academic-fraud-detector](https://github.com/wooly99/geng-academic-fraud-detector)、[AcademicIntegrityHunter](https://github.com/NeoSpecies/AcademicIntegrityHunter)、[academic-integrity-geng](https://github.com/jingshouyan/academic-integrity-geng) | 将统计异常和检查维度留作人工复核线索，避免把未经当前数据验证的阈值叠加进风险分 |

## 大批量核验复验

文献与资源各用 201 条离线样例复现了同一问题。前 200 条请求失败而最后一条成功时，旧逻辑仍判为服务全部失败。现按全部已尝试条目计算 `online_error_count`，报告明细继续最多显示 200 条。主动跳过的条目不参与判断。全部请求失败仍触发失败诊断，混合结果保留逐项异常，不会被误判为全站故障。

## 同名输出复验

两次模拟审查共用一个输出前缀时，旧记录摘要为 Alpha，网页、桌面和草稿依据却读到 Beta-longer。改用每次运行的独立报告副本后，本机 HTTP 请求和重载历史均读到各自的内容。失败诊断也存档 HTML。用户选择的输出目录仍提供最新报告。没有可用运行清单的旧记录无法自动还原此前已被覆盖的文件。

## 跨运行草稿复验

两份完整报告与一份范围受限报告共用输出前缀。修复前，第一份报告的期刊信被第三份覆盖。新报告在渲染前写入本次运行的草稿目录。使用模拟草稿交叉验证 HTML 的动作上下文与桌面 JSON 读取，三份报告均能分别读回自己的中英文草稿、文章身份和两条生成记录。旧报告的草稿路径保持不变，已经被覆盖的内容无法自动恢复。

## 同一审查内的草稿复验

5 个独立进程同时改写同一份期刊信时，旧版只留下 1 份新稿，5 份备份都指向相同的手改内容。现按草稿目录协调读写，先备份原稿并准备身份文件和日志，最后替换 Markdown。在 Linux 上分别使用 Python 3.11 和 3.14，每轮 6 个进程、24 个线程共写入 96 次。每轮都能按 97 条记录核对手工修改、各次生成和最终正文。

使用模拟正文、真实本机 HTTP、Chromium 和 Tk 窗口，验证了两种语言、两类草稿在两端交替生成和读取。备份或写入失败时两端会报错，损坏的生成日志保留原样。新版 HTML 在重新生成同一份草稿时还会备份文本框里的修改，独立编辑器中的内容需要先保存到磁盘。

### 历史版本只读预览

从本次审查的 `followups/history/` 按文件名读取备份时间、语言和类型，生成日志只用于标注来源。日志缺失、损坏或上次写入中断时，仍能找到独立保存的旧稿。忽略链接、其他文件和其他语言的版本。预览失败不会覆盖当前编辑，也不会新增生成记录。

Chromium 分别通过 Web Runner 和独立动作服务打开合成报告，在 320 到 1280 像素的 8 种宽度检查预览控件。延迟一个中文响应后切换到英文，英文预览和未保存的正文保持正确。模拟断线和旧版服务时，页面提示启动或更新服务，恢复后在当前页面刷新列表即可重试。Linux Xvfb 下用 1040 × 640 的 Tk 窗口读取 8 份中英文备份，另测了 104 条记录的滚动、受损日志和选中前文件被移走的情况。

## 下一轮建议

1. 在 Windows 实机上复验桌面端和报告动作服务同时保存同一份草稿的行为。
2. 让中断恢复成本可量化。模拟文献服务限流和第 50 条后中断，统计下一次运行的实际请求数，再决定分批落盘与退避策略。

可在安装测试依赖后运行以下检查。

```sh
python -m py_compile paper_audit.py veritas/*.py tests/test_core.py
python -m pytest tests/test_core.py -q
python paper_audit.py --help
python -c 'from veritas.evaluation import run_replay_suite; assert all(r.passed for r in run_replay_suite())'
```
