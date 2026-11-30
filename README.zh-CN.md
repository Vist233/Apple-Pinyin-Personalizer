# Apple Pinyin Personalizer

[English](README.md)

用本地语料做苹果简体拼音原生引擎实验，并核验共享词库部署。两类结果分开报告：桥接引擎的候选成绩，不等于正在运行的 GUI 输入法成绩；两者的自适应模型目录不同。

桥接配置的一次实验中，已见语料首选正确率从 **83.40% 提高到 93.78%**，留出语料从 **80.52% 提高到 80.80%**。这主要是重复表达记忆，不能声称 GUI 模型获得相同收益。

真实系统侧已核验：100条候选表达中，96条进入双方共用词库，净增95个词对。真正停写后取得的部署前词库基准全部保留，原输入源已恢复。4条未被原生引擎收录，没有强行写数据库。

全量补充另走独立用户词典：96篇日记全部纳入提取，**9,235个去重中文词句已追加**，原有**9条文本替换和2,936个学习词对全部保留**。162个同码冲突改用备用码，不覆盖旧项。用户已明确允许可能的Apple账户同步；其他设备实际到账情况未测试。这是固定词句词典，不能当作整句模型训练。[覆盖范围、备份和恢复边界](docs/full-diary-dictionary.md)。

## 已验证的成果

| 分组 | 训练前 | 训练后 |
| --- | ---: | ---: |
| 已见语料，3,440 条 | 2,869 条正确 | 3,226 条正确 |
| 留出语料，1,786 条 | 1,438 条正确 | 1,443 条正确 |
| 普通中文合成对照，50 条 | 50 条正确 | 50 条正确 |
| 实际重放，392 条 | 0 条是首选 | 391 条是首选 |

桥接已见语料中有417条改善、60条退步。共享部署的旧词保全以停写后的当前用户词库为基准；运行中的GUI缓存不能用一份旧磁盘快照代表。实验没有证明普遍泛化、GUI排名等价或系统重启后的长期保留。

## 使用范围

已验证环境是 macOS 27.2、Apple Silicon、原生简体全拼。核心调用苹果私有框架，其他版本需要先做兼容性验证。它不替换键盘，不需要模型 API 或密钥，也没有后台常驻服务。暂不支持 iPhone 模型个性化或跨设备学习同步。

## 全量追加

` supplement --source /path/to/notes --work-dir ../ime-private/supplement-01` 只准备独立私有补充包。检查清单并明确允许可能的Apple账户同步后，运行 `deploy-replacements --work-dir ../ime-private/supplement-01 --allow-cloud-sync`。先备份，保留原码，核验全部旧项和新增项。[完整流程](docs/full-diary-dictionary.md)。

## 重放实验

所有环境、语料、日志和备份都放在仓库外：

```sh
python3 -m venv ../ime-venv
../ime-venv/bin/python -m pip install .
../ime-venv/bin/ime-personalizer info --work-dir ../ime-private/probe
../ime-venv/bin/ime-personalizer prepare \
  --source /path/to/markdown-notes --work-dir ../ime-private/run-01
../ime-venv/bin/ime-personalizer evaluate \
  --work-dir ../ime-private/run-01 --label baseline
```

先检查错误候选对应的原文、错字和多音字，把允许训练的样本 ID 写入仓库外的 JSON 数组。然后运行 12 条试验：

```sh
../ime-venv/bin/ime-personalizer deploy \
  --work-dir ../ime-private/run-01 \
  --reviewed-ids ../ime-private/reviewed-ids.json --label pilot --limit 12 \
  --quiesce-input-method
../ime-venv/bin/ime-personalizer evaluate \
  --work-dir ../ime-private/run-01 --label after-pilot
```

`deploy` 会修改共享词库；先完成正在输入的内容。经授权的停写选项会临时切到已启用ABC、确实停止当前用户的原生输入法进程，并在结束后恢复原输入源。工具在协调前后备份，再做不学习的预检；单批最多30条，检查容量及当前旧词保留。`train` 用于桥接模型实验，不能冒充GUI效果验收。

增量处理时，用新的工作目录，并给 `prepare` 加上 `--previous` 指向上一轮目录。它会跳过未变化文件和已知表达。

## 继续阅读

- [原理、完整方案、执行过程和踩坑](docs/how-it-works-and-pitfalls.md)
- [评测方法与汇总结果](docs/results.md)
- [隐私边界与发布检查](docs/privacy-and-release.md)
- [引导 AI 使用的 SKILL.md](SKILL.md)

仓库只保留代码、合成示例和汇总结果。没有私人语料、个人词库、模型状态、原始日志或密钥。
