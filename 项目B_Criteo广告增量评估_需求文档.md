# 项目B需求文档｜基于随机对照实验的广告投放增量效果评估

> 文档版本：v1.0 · 实施前需求
> 来源：《互联网数分_10天求职学习打卡手册_修订版.md》第05节、第06节及每日打卡相关安排。以下将原要求按独立项目重组，编号、独立目录与验收勾选项为便于执行而新增；不代表已完成的成果。

## 1. 项目目标与范围

**业务目标：** 利用公开随机广告实验数据开展离线二次分析，估计实验分组的访问与转化差异，检查结果可靠性、探索异质效应，并提出未来实验及投放策略建议。

**时间预算：** 10h（核心分析8h + HTML展示2h）；Uplift额外3–5h，非必做。

**技术栈：** Python、Pandas、SciPy、Statsmodels、Jupyter Notebook、Plotly、Git；选修 Scikit-learn。

**展示原则：** 分析为主，展示为辅。不开发前后端系统、不做实时数据服务、登录或复杂交互，不要求使用 Streamlit、React、FastAPI、Power BI。

## 2. 功能与分析需求总览

| 编号 | 必做分析需求 | 验收产物 |
|---|---|---|
| B01 | 核对数据版本、字段、抽样与分组 | 数据说明与质量检查表 |
| B02 | 按随机分配组计算访问率、转化率及增量差异 | 分组样本量、事件数、效应值、区间与检验结果 |
| B03 | 特征平衡及探索性分群效果 | SMD与分群效应表、样本量、置信区间 |
| B04 | 业务决策：解释统计与业务意义，给出未来实验样本量规划 | 实验分析报告与策略建议 |
| B05 | 成果展示：将真实统计图和结论组织为浏览器可打开的HTML | HTML报告及合规展示入口 |
| B06（选修） | T-Learner及离线增量排序评价 | 独立测试集上的Qini/AUUC或累计增量曲线 |

## 3. 数据、方法与实施清单

**定位：** 广告商业化、实验分析、数据科学；真实随机实验数据的离线二次分析。

数据：[Criteo AI Lab](https://ailab.criteo.com/criteo-uplift-prediction-dataset/)；[Hugging Face 数据入口](https://huggingface.co/datasets/criteo/criteo-uplift)。不同版本规模、字段可能不同；原始发布资料介绍约2500万条记录，含匿名特征、treatment、visit、conversion 等。实际下载时记录版本与条数。发布者说明原始数据经过非均匀抽样，不能反推出线上真实增量水平。遵守数据使用许可，不公开上传原始数据。

| 任务 | 时长 | 交付 |
|---|---:|---|
| 读取、抽样、字段与分组核查 | 1.5h | 数据说明、质量表 |
| 实验组/对照组效果 | 2h | visit、conversion、差值、95%CI、p值 |
| 特征平衡与分群分析 | 2h | SMD、分层效应和样本量 |
| 业务决策与实验设计 | 1.5h | MDE、样本量、局限、建议 |
| 复现、导出 | 1h | Notebook、结果表 |

- [ ] 采用固定随机种子的全体等概率抽样（内存不足则分块或使用已发布子集）；稀有转化事件不足时增加样本或降低结论力度，不能为追求显著性反复抽样。
- [ ] 检查 treatment/visit/conversion 的取值、缺失、分组人数与基线；重复特征行不必然是重复用户，若无用户ID不能声称完成用户级去重。
- [ ] 若官方未提供适用版本的预设分配比例，不将组间不等量直接判成 SRM，不假定50:50；报告观察比例并说明无法确认原设计。
- [ ] 主分析按 treatment 分组（ITT思路）；如存在 exposure 字段，不用实际曝光替代随机分配直接声称因果。
- [ ] 计算组内转化率、绝对百分点差、相对提升、比例 Z 检验与差值置信区间；小事件数时用适合稀有事件的方法，报告不确定性。
- [ ] 根据少量预先选择的匿名特征分位数做探索性分群，报告各组人数/置信区间；不将匿名特征解释为年龄或消费力。
- [ ] 报告分层多重比较和数据抽样限制，不把样本内效应冒充真实广告 ROI；没有成本数据就不计算真实ROI/CPA。
- [ ] 给出一个未来线上实验的样本量计算及策略建议，明确这是方案而非真实上线结果。

### Uplift 选修（额外3–5h，10天内不强制）

T-Learner 在 treatment=0/1 训练两套概率模型，预测差作为异质效应估计；固定训练/测试划分，比较随机投放与按 uplift 排序的累计增量曲线、Qini/AUUC。避免用同一数据选择策略又报告收益；因公开数据抽样及混合实验限制，结果仅为该基准上的离线评价。若时间不足，项目标题不写 Uplift 建模，避免简历承诺未完成的内容。

## 4. 可视化与成果展示要求

使用已有 Jupyter Notebook 和 Plotly，直接导出浏览器可打开的报告，无需运行服务器。只需要悬停查看数值、放大图表等基础交互，无需按钮或实时统计计算。

| 学习与实做 | 时间 |
|---|---:|
| Plotly Express 条形图、误差线、标签及 HTML 导出 | 1h |
| 整理报告文字、图表、导出与离线核对 | 1h |

报告结构：实验背景与数据 → 分组及质量检查 → 访问率/转化率对比 → 效应值及95%置信区间 → 探索性分群效果 → 业务决策与局限。Uplift 仅在实际完成时展示。区间图使用百分点或比例的一致单位，标注样本量与零效应参考线。

推荐做法：将 Plotly 图表通过 `to_html(full_html=False, include_plotlyjs=True)`（第一张）及 `include_plotlyjs=False`（后续图）嵌入同一份简单 HTML 文档，或使用 Notebook 导出 HTML 后检查图表是否正常显示。无需学习 HTML/CSS，使用简单标题、段落和图表布局即可。

```python
# 示例：results 为已经计算好的真实效应结果表，非模拟实验数据
import plotly.express as px
fig = px.bar(results, x="metric", y="effect_pp",
             error_y="ci_upper_distance", error_y_minus="ci_lower_distance")
fig.add_hline(y=0)
fig.write_html("effect.html", include_plotlyjs=True)
```

误差线字段是效应点估计到上下限的非负距离，不是置信区间端点。发布前用浏览器离线打开检查。允许公开时可将静态 HTML 放到 GitHub Pages（不需要后端）；不允许时保留本地报告和合规截图。不要把原始行级数据、密钥、受限特征嵌入 HTML，检查图表的底层数据。

## 5. 代码与交付物组织

建议独立仓库或总仓库中的独立目录（目录命名是实施建议，可按实际情况调整）。

```text
criteo-experiment-analysis/
├── notebooks/            # 数据质量、实验评估、分群与选修建模
├── scripts/              # 抽样、统计与导出
├── data/processed/       # 合规聚合结果
├── docs/                 # 数据说明、实验报告、未来实验方案
├── portfolio/            # HTML报告、合规截图
├── requirements.txt
├── .gitignore
└── README.md
```

原始数据、密钥、环境文件加入 `.gitignore`；遵循数据许可，仅发布允许公开的聚合结果。作品链接若无法公开访问，以本地成果及合规截图作为面试演示备用。

## 6. 最终验收（Definition of Done）

- [ ] Notebook 从数据读取至统计结果能够复现，记录随机种子、版本与样本量。
- [ ] 访问与转化两项结果均报告组内比例、绝对差值、相对提升（基线非零时）、95%CI与适用检验结果。
- [ ] 完成分组质量检查、特征平衡检查、探索性分群及未来实验样本量规划；明确限制。
- [ ] HTML报告离线可打开，图表与结果表一致，未嵌入受限原始行级数据。
- [ ] README 包含真实结果、方法、复现步骤、局限及展示入口；未实现Uplift则不写入简历成果。
- [ ] 不编造业务增长、模型提升或上线结果；简历仅描述本人实际完成内容。
- [ ] 准备3分钟项目讲解和10分钟技术追问：业务问题、粒度、指标口径、分析方法、真实发现、局限、策略验证。

## 7. 进度与止损

- Day 06–08：完成核心分析（8h）；Day 09–10：Plotly学习及HTML制作（2h）。
- 下载失败时优先采用合规发布子集；仍无法取得时可改用 Hillstrom 随机邮件实验数据，并将项目改为营销实验分析，不沿用广告数据结论。
- 进度不足优先砍掉Uplift建模，再简化分群和图表；保留实验质量检查、主要效应与不确定性、真实结论及可复现报告。

## 8. 相关学习资源

- [StatQuest 视频目录](https://statquest.org/video-index/)
- [Microsoft SRM 研究](https://www.microsoft.com/en-us/research/publication/diagnosing-sample-ratio-mismatch-in-online-controlled-experiments-a-taxonomy-and-rules-of-thumb-for-practitioners/)
- [Statsmodels 文档](https://www.statsmodels.org/stable/)
- [Plotly 官方入门](https://plotly.com/python/getting-started/)
- [Plotly HTML 导出](https://plotly.com/python/interactive-html-export/)

---
**实施状态说明：** 原手册尚未实际下载、跑通数据或发布作品。本需求文档继承其数据版本、字段与许可核查要求，时长为预估，并非实测工时。
