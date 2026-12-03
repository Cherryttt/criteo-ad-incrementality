# 基于随机对照实验的广告投放增量效果评估

使用 Criteo 官方 v2.1 真实数据完成的离线二次分析。已完成 B01–B05：数据核查、分组评估、特征平衡与分群、未来实验规划、离线展示。B06 Uplift 建模未实施。

**展示入口：[离线交互报告](portfolio/report.html)**（在文件管理器中双击打开，无需服务器或联网）。

## 真实结果

从 13,979,592 行全体中，用固定种子 20261203 等概率无放回抽取 2,000,000 行。对照组300,348行，实验组1,699,652行。

| 指标 | 对照组 | 实验组 | 差值（百分点） | 95%CI（百分点） | 相对提升 | 双侧p |
| --- | --- | --- | --- | --- | --- | --- |
| 访问 | 3.8106% | 4.8655% | +1.0549 | [0.9787, 1.1301] | +27.68% | 9.95e-140 |
| 转化 | 0.1978% | 0.3073% | +0.1095 | [0.0911, 0.1270] | +55.38% | 9.10e-25 |

两项主比较 Holm 校正后仍有统计证据。12个特征最大绝对SMD约0.0500；f0分层有异质性线索，f1分位边界退化为单组。全量汇总方向一致，但它包含样本，不是独立验证。

**这些是公开抽样数据中的差异，不是真实线上广告增长。** 原始数据经非均匀抽样；没有成本、收入、用户ID和实验ID，不能计算真实ROI/CPA或估计聚类误差。按treatment采用ITT思路，不按exposure重分组；未假定50:50进行SRM检验。

## 交付物

- [已执行Notebook](notebooks/01_criteo_experiment.ipynb)：从读取数据到结果导出，保留聚合输出。
- [完整分析报告](docs/实验分析报告.md)、[数据说明与质量检查](docs/数据说明与质量检查.md)。
- [未来实验方案](docs/未来实验方案.md)：假设基线0.2%、相对MDE10%、功效80%，每组822,399个有效用户，预留10%后共1,827,554人。
- [3分钟讲解与10分钟追问](docs/项目讲解与技术追问.md)。
- `data/processed/`：来源清单、主效应、质量表、SMD、分层明细、全量对照及样本量表。
- `portfolio/`：独立HTML与浏览器核验后的截图。
- [验收记录](docs/验收记录.md)。

## 复现（Windows PowerShell / Python 3.12）

在本项目目录执行；原始压缩文件约311MB，本地环境和分析文件建议预留2GB空间。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/prepare_data.py
.\.venv\Scripts\python.exe scripts/test_analysis.py
.\.venv\Scripts\python.exe scripts/analysis.py
.\.venv\Scripts\python.exe scripts/build_report.py
.\.venv\Scripts\python.exe scripts/build_notebook.py --execute
.\.venv\Scripts\python.exe scripts/test_analysis.py --artifacts
Start-Process .\portfolio\report.html
```

已提供本地 `.venv`、原始数据及抽样文件，当前机器可直接从自检开始。`prepare_data.py` 校验源文件SHA256并从全体重建样本，下载已存在且校验通过时不重复下载。下载中断后重跑；半成品不会当作有效原始数据。跨机器先按requirements安装依赖；首次下载需要网络。Notebook打开后也可按顺序运行。

核心方法：Wilson组内区间、Newcombe两比例差区间、双侧比例Z检验（稀有事件用Fisher）、主指标Holm校正、探索性分群BH校正及异质性Q检验。95%CI为逐项区间；原始混合实验及抽样带来的不确定性未被覆盖。分箱和抽样口径见[事前分析计划](docs/analysis_plan.md)。

## 数据来源与合规

[Criteo官方说明](https://ailab.criteo.com/criteo-uplift-prediction-dataset/)；[官方固定数据版本](https://huggingface.co/datasets/criteo/criteo-uplift/tree/2424920019e49d52d72c13ac1143ec5d53af276b)。

引用：Diemert E., Betlei A., Renaudin C., Amini M.-R. (2018). *A Large Scale Benchmark for Uplift Modeling*. AdKDD 2018。

数据声明CC-BY-NC-SA-4.0。保留署名及适用许可，公开前确认使用场景。代码与聚合结果在 GitHub 公开发布（仓库 `criteo-ad-incrementality`）；`data/raw/`、`data/interim/`、环境和密钥已被`.gitignore`排除，不在公开范围。HTML和Notebook输出仅含聚合统计。原始需求文档保持不变。

项目由AI辅助实现并在本机运行核验；面试前请理解方法和代码，简历不写未实施建模、真实上线或虚构收益。
