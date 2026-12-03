"""Build human-readable deliverables from aggregate results only."""
import html
import json
from importlib.metadata import version
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from analysis import ROOT

NAMES = {'visit': '访问', 'conversion': '转化'}
COLORS = ['#8494a7', '#087f8c']
SOURCES = [
    ('Criteo 官方说明、版本勘误与许可', 'https://ailab.criteo.com/criteo-uplift-prediction-dataset/'),
    ('本次使用的官方 Hugging Face 数据卡（固定版本）', 'https://huggingface.co/datasets/criteo/criteo-uplift/blob/2424920019e49d52d72c13ac1143ec5d53af276b/README.md'),
    ('Diemert 等，A Large Scale Benchmark for Uplift Modeling，AdKDD 2018', 'https://openreview.net/pdf?id=Q83-QeTB9lS'),
    ('Statsmodels：两独立比例差置信区间', 'https://www.statsmodels.org/stable/generated/statsmodels.stats.proportion.confint_proportions_2indep.html'),
    ('Statsmodels：两独立比例检验的功效', 'https://www.statsmodels.org/stable/generated/statsmodels.stats.proportion.power_proportions_2indep.html'),
    ('Plotly：离线 HTML 导出', 'https://plotly.com/python/interactive-html-export/'),
]


def read(name):
    return pd.read_csv(ROOT / 'data/processed' / f'{name}.csv')


def pformat(p):
    return '不适用' if pd.isna(p) else ('<1e-300（数值下溢）' if p == 0 else f'{p:.3g}')


def effect_table(frame):
    rows = []
    for r in frame.to_dict('records'):
        rows.append({'指标': NAMES[r['metric']], '对照人数': r['n_control'], '实验人数': r['n_treatment'],
                     '对照事件': r['events_control'], '实验事件': r['events_treatment'],
                     '对照率': f"{r['rate_control']:.4%}", '实验率': f"{r['rate_treatment']:.4%}",
                     '差值（百分点）': f"{r['effect_pp']:+.4f}",
                     '95%CI（百分点）': f"[{r['ci_low_pp']:.4f}, {r['ci_high_pp']:.4f}]",
                     '相对提升': f"{r['relative_lift_pct']:.2f}%", '双侧p': pformat(r['p_value'])})
    return pd.DataFrame(rows)


def style(fig, title, height=400):
    fig.update_layout(title=title, template='plotly_white', height=height,
                      font=dict(family='Microsoft YaHei, sans-serif', size=13, color='#24364a'),
                      margin=dict(l=65, r=35, t=70, b=65), paper_bgcolor='white',
                      colorway=COLORS, legend=dict(orientation='h', y=1.15))
    return fig


def figures(tables):
    main, counts, balance, subs, plan = [tables[k] for k in ['main_effects', 'group_counts', 'feature_balance', 'subgroup_effects', 'sample_size_plan']]
    figs = {}
    figs['groups'] = style(go.Figure(go.Bar(x=['对照组', '实验组'], y=counts.n.tolist(),
            text=[f'{n:,}' for n in counts.n], textposition='outside', marker_color=COLORS,
            hovertemplate='%{x}<br>人数=%{y:,}<extra></extra>')), '分组人数｜观察比例，不作 50:50 SRM 判断')
    figs['groups'].update_yaxes(title='样本人数')
    rates = make_subplots(rows=1, cols=2, subplot_titles=['访问率', '转化率'])
    effects = make_subplots(rows=1, cols=2, subplot_titles=['访问差值', '转化差值'])
    for i, r in enumerate(main.to_dict('records'), 1):
        rates.add_trace(go.Bar(x=['对照组', '实验组'], y=[100*r['rate_control'], 100*r['rate_treatment']],
            marker_color=COLORS, showlegend=False,
            error_y=dict(type='data', array=[100*(r['control_ci_high']-r['rate_control']), 100*(r['treatment_ci_high']-r['rate_treatment'])],
                         arrayminus=[100*(r['rate_control']-r['control_ci_low']), 100*(r['rate_treatment']-r['treatment_ci_low'])]),
            customdata=[[r['n_control'], r['events_control']], [r['n_treatment'], r['events_treatment']]],
            hovertemplate='%{x}<br>比例=%{y:.4f}%<br>n=%{customdata[0]:,}<br>事件=%{customdata[1]:,}<extra></extra>'), row=1, col=i)
        rates.update_yaxes(title_text='比例（%）', row=1, col=i)
        effects.add_trace(go.Scatter(x=[r['effect_pp']], y=[NAMES[r['metric']]], mode='markers', marker=dict(size=14, color=COLORS[1]), showlegend=False,
            error_x=dict(type='data', array=[r['ci_high_pp']-r['effect_pp']], arrayminus=[r['effect_pp']-r['ci_low_pp']]),
            customdata=[[r['ci_low_pp'], r['ci_high_pp'], r['n_control'], r['n_treatment']]],
            hovertemplate='差值=%{x:.4f} pp<br>95%CI=[%{customdata[0]:.4f}, %{customdata[1]:.4f}]<br>对照n=%{customdata[2]:,}<br>实验n=%{customdata[3]:,}<extra></extra>'), row=1, col=i)
        effects.add_vline(x=0, line_dash='dash', line_color='#8b97a4', row=1, col=i)
        effects.update_xaxes(title_text='实验 − 对照（百分点）', range=[-r['ci_high_pp']*.12, r['ci_high_pp']*1.2], row=1, col=i)
    figs['rates'] = style(rates, '组内比例及 Wilson 95%CI｜两个面板使用不同纵轴刻度')
    figs['effects'] = style(effects, '主要差值及 Newcombe 95%CI｜两个面板使用不同横轴刻度', 320)
    bal = balance.sort_values('abs_smd')
    fig = go.Figure(go.Bar(x=bal.abs_smd.tolist(), y=bal.feature.tolist(), orientation='h', marker_color=COLORS[1],
                          hovertemplate='%{y}<br>|SMD|=%{x:.4f}<extra></extra>'))
    fig.add_vline(x=.1, line_dash='dash', line_color='#b06436')
    fig.update_xaxes(title='绝对标准化均值差；0.1 仅为经验参考线', range=[0, .115])
    figs['balance'] = style(fig, '特征平衡｜均值接近不能证明原始随机化完整有效', 460)
    for metric in ['visit', 'conversion']:
        s = subs[(subs.feature == 'f0') & (subs.metric == metric)]
        fig = go.Figure(go.Scatter(x=s.effect_pp.tolist(), y=s.group.tolist(), mode='markers',
            marker=dict(size=12, color=COLORS[1]),
            error_x=dict(type='data', array=(s.ci_high_pp-s.effect_pp).tolist(), arrayminus=(s.effect_pp-s.ci_low_pp).tolist()),
            customdata=s[['n_control', 'n_treatment', 'ci_low_pp', 'ci_high_pp', 'p_bh_all_subgroups']].values.tolist(),
            hovertemplate='%{y}<br>差值=%{x:.4f} pp<br>对照n=%{customdata[0]:,}<br>实验n=%{customdata[1]:,}<br>95%CI=[%{customdata[2]:.4f}, %{customdata[3]:.4f}]<br>BH q=%{customdata[4]:.3g}<extra></extra>'))
        fig.add_vline(x=0, line_dash='dash', line_color='#8b97a4')
        fig.update_xaxes(title='实验 − 对照（百分点）')
        figs[f'subgroup_{metric}'] = style(fig, f'f0 分群：{NAMES[metric]}差值｜合并重复分位边界后的 3 组', 350)
    figs['planning'] = style(go.Figure(go.Scatter(x=plan.relative_mde_pct.tolist(), y=plan.total_with_10pct_loss.tolist(), mode='lines+markers',
            line_color=COLORS[1], hovertemplate='相对MDE=%{x}%<br>总入组数=%{y:,}<extra></extra>')), '未来实验样本量｜基线 0.2%，双侧 α=0.05，功效 80%，预留 10% 无效样本')
    figs['planning'].update_xaxes(title='相对 MDE（%）', tickvals=plan.relative_mde_pct.tolist())
    figs['planning'].update_yaxes(title='两组总入组人数')
    return figs


def md_table(frame):
    safe = frame.fillna('不适用').astype(str)
    return '\n'.join(['| ' + ' | '.join(safe.columns) + ' |', '| ' + ' | '.join(['---']*len(safe.columns)) + ' |'] +
                     ['| ' + ' | '.join(row) + ' |' for row in safe.values.tolist()])


def build():
    names = ['group_counts', 'main_effects', 'full_population_effects', 'quality_checks', 'feature_balance',
             'subgroup_effects', 'subgroup_boundaries', 'heterogeneity_tests', 'sample_size_plan']
    tables = {n: read(n) for n in names}
    manifest = json.loads((ROOT / 'data/processed/source_manifest.json').read_text(encoding='utf-8'))
    figs = figures(tables)
    main = tables['main_effects'].set_index('metric')
    c, t = tables['group_counts'].set_index('treatment').loc[[0, 1]].to_dict('records')
    v, conv = main.loc['visit'], main.loc['conversion']
    plan = tables['sample_size_plan'].query('relative_mde_pct == 10').iloc[0]
    max_smd = tables['feature_balance'].abs_smd.max()
    paragraphs = [
      ('01 · 业务问题与结论', [
        '问题：获得广告投放资格的实验组，是否比随机留出的对照组有更高访问率、转化率？分析粒度为发布数据的一行（官方描述为用户）；无用户ID，不能独立验证用户唯一性。',
        f'在固定随机样本 2,000,000 行中，访问率从 {v.rate_control:.4%} 到 {v.rate_treatment:.4%}，差值 {v.effect_pp:+.4f} 个百分点；转化率从 {conv.rate_control:.4%} 到 {conv.rate_treatment:.4%}，差值 {conv.effect_pp:+.4f} 个百分点。两项区间均高于零。',
        '建议：保留“广告分组对应正向访问和转化差异”的基准证据，进入新的线上随机实验验证。不能据此承诺线上增长、直接扩大预算或计算真实 ROI。'], [], []),
      ('02 · 数据版本与实验口径', [
        f'来源为 Criteo 官方 Hugging Face 的 criteo-research-uplift-v2.1.csv.gz，revision={manifest["revision"]}。压缩文件 {manifest["source_bytes"]:,} 字节，SHA256={manifest["source_sha256"]}；分块实读 {manifest["source_rows"]:,} 行，16 列。',
        '官网保留旧版本约 2,530 万行及版本勘误；本次实际使用修订版 13,979,592 行、f0–f11 共12个匿名特征。数据卡开头“25M/11 features”的旧叙述与实际文件不同，以固定文件、字段和扫描结果为准。修订版处理了旧版广告主差异造成的泄漏，但这不消除非均匀抽样限制。',
        '抽样：seed=20261203，NumPy PCG64 生成全体行号中 2,000,000 个无放回随机索引，排序后分块提取。每行等入样概率；没有只读文件前N行，也没有为了显著性重复换种子。',
        '主分析遵循 ITT 思路：始终按 treatment 分组，分母包含所有分配到该组的样本；visit/conversion 分别是二元访问/转化事件。exposure 仅作诊断，不按实际曝光重分组。官方未提供本文件的实验ID、观测时长、随机化日志和适用的预设分配概率。'], [], []),
      ('03 · 质量与分组核查', [
        f'全量与样本未发现缺失、非二元标签或非有限特征值；全量 conversion=1 且 visit=0 的记录为 0。样本对照 {c["n"]:,} 行、实验 {t["n"]:,} 行，实验占比 {t["n"]/2_000_000:.4%}。',
        '数据卡的 Treatment Ratio≈0.85 是发布数据描述，不能当作原实验预注册概率。未运行假定 50:50 或以观察比例作为期望比例的 SRM 检验；分组比例不能独立证明分流正常或异常。',
        '样本有 43,668 行匿名特征与先前行完全相同，32,537 行整行重复（均为超出首次出现的计数）；因没有用户ID，全部保留，不能宣称做了用户级去重。重复形态也意味着无法完全排除行间依赖。',
        f'实验组实际 exposure=1 为 {t["exposure"]:,} 行，占实验组 {t["exposure"]/t["n"]:.4%}；对照曝光为 0。未曝光者仍进入实验组分母。'], [tables['group_counts']], ['groups']),
      ('04 · 整体效果与不确定性', [
        '绝对差值 = 100×(实验比例−对照比例)，单位为百分点（pp）；相对提升 = (实验比例/对照比例−1)×100%。相对提升不能当成绝对百分点。',
        '组内比例采用 Wilson 95%CI，差值采用 Newcombe-Wilson 95%CI，检验使用双侧 pooled proportion Z；若任一组事件或非事件少于5则用 Fisher 精确检验。主分析两组事件数充足，未触发 Fisher。',
        f'两指标 Holm 校正后 p：visit={pformat(v.p_holm_2metrics)}，conversion={pformat(conv.p_holm_2metrics)}。图中区间为逐项95%区间，未作同时覆盖率校正；Z检验与Newcombe区间来自不同近似方法。',
        f'业务尺度：样本转化差值相当于每一万条同口径记录约 {conv.effect_pp*100:.2f} 个额外转化事件（区间 {conv.ci_low_pp*100:.2f}–{conv.ci_high_pp*100:.2f}），仅用于理解样本差值，不是线上转化预测。'], [effect_table(tables['main_effects'])], ['rates', 'effects']),
      ('05 · 特征平衡与探索性分群', [
        f'SMD=(实验均值−对照均值)/sqrt((实验方差+对照方差)/2)。12个特征最大 |SMD|={max_smd:.4f}，均低于经验参考线0.1；这只描述均值差异，不能保证分布完全相同、无选择偏差或随机化有效。',
        '读取结果前选定 f0、f1。按合并样本四分位切分，并合并重复边界：f0 得到3组（100万、50万、50万行）；f1仅剩1组，无法进行组间异质性检验。Q1/Q2/Q3是合并后的区间标签，并非等人数四分位组。不将 f0/f1解释为年龄、消费力或业务人群。',
        '所有分群×指标检验统一 BH FDR 校正；区间仍为逐项95%CI，不能称为FDR校正区间。另以风险差逆方差Q检验直接比较 f0 的分层效应，计划中的四个特征×指标检验按 Holm 校正，无法估计的 f1 项按p=1计入校正后标为不适用。',
        'f0存在样本内异质性线索，但匿名变量不能直接形成可执行的投放人群；分群并非独立测试集上的策略收益。一个分群显著、另一个不显著，也不能单凭此断言分群效果不同。'], [tables['feature_balance'].round(6), tables['subgroup_boundaries']], ['balance', 'subgroup_visit', 'subgroup_conversion']),
      ('06 · 分群明细与全量稳健性对照', [
        '下表列出每个分群的事件数、分母、区间和校正p值。f1单组等于整体样本，保留它用于透明展示退化分箱，不解读为分群发现。',
        '全量汇总与随机样本差值方向一致。全量结果包含分析样本，是嵌套的稳健性核对，不是独立重复实验；不比较两者显著性来选择更漂亮的结果。极小p值可能出现浮点下溢，显示为<1e-300，CSV另存log10_p_value。'], [], []),
      ('07 · 未来线上实验方案', [
        f'设计假设：转化为唯一主要指标，基线0.2%，希望检测相对提升10%（0.2%→0.22%，绝对0.02个百分点），独立用户1:1分组，双侧α=0.05，power=0.80。正态两比例功效法需要每组 {int(plan.n_per_arm):,} 个有效用户，共 {int(plan.total_n):,}；按10%无效样本预留后每组 {int(plan.n_per_arm_with_10pct_loss):,}，总计 {int(plan.total_with_10pct_loss):,}。',
        '0.2%是明确的规划假设，不是从公开数据恢复的线上基线；上线前用同口径历史数据重新估计基线、可接受MDE、流量和成本。10%预留仅解决有效样本数，不消除差异性缺失偏差。',
        '建议用户级持久哈希分流，资格在分流前固定，保留随机分配和曝光日志；拟定7天转化窗口，至少覆盖两个完整周的入组周期，再等待最后入组者窗口成熟。实际工期=满足样本量和周期约束的入组期+观察等待期；无日流量数据不虚构完成天数。',
        '预注册ITT口径、唯一主要指标、样本量及停止规则；访问为辅助指标，成本和负面体验为护栏。上线后按真实配置1:1检查SRM，检查跨组污染、日志丢失和差异缺失；固定周期到期再检验，不每天偷看p值后提前停止。',
        '如要验证异质投放，在新数据中预先定义可解释特征及分层交互检验，再独立比较分层策略与统一策略。取得成本和价值数据后才评估每增量转化成本；本项目没有成本、收入、广告主ID，未计算ROI/CPA。'], [tables['sample_size_plan']], ['planning']),
      ('08 · 局限、复现与使用范围', [
        '这是公开随机实验数据的离线二次分析。原数据来自多次实验并经非均匀抽样，无法恢复真实广告增量；ITT只是分组口径，不让公开选择样本自动成为原始实验的无偏因果估计。',
        '区间和p值条件于行级独立、二项结果近似；缺少用户ID、广告主ID和实验ID，无法估计聚类标准误或分实验校正。这些区间不包含原始抽样机制、混合实验和隐藏依赖带来的全部不确定性。随机抽样时未使用有限总体校正，意图是基准样本的统计不确定性，并非估计固定CSV均值的纯抽样误差。',
        '报告只内嵌聚合统计：分组、均值、区间、分箱边界及样本量；不嵌入原始行级数据或密钥。Plotly脚本内嵌，双击HTML即可离线浏览。原始与抽样数据仅本地保存并由.gitignore排除，未上传或发布。',
        '数据声明 CC-BY-NC-SA-4.0；保留Criteo与论文署名，数据衍生成果按适用许可要求使用；作品展示保持本地，公开前另行确认使用场景与许可。B06 Uplift建模未实施，不写模型提升或真实上线成果。'], [], []),
    ]
    sub = tables['subgroup_effects']
    detail = pd.concat([sub[['feature', 'group']].reset_index(drop=True), effect_table(sub)], axis=1)
    detail['BH校正p'] = sub.p_bh_all_subgroups.map(pformat)
    paragraphs[5][2].extend([detail, tables['heterogeneity_tests'], effect_table(tables['full_population_effects'])])
    out = ROOT / 'portfolio'
    out.mkdir(exist_ok=True)
    sections_html, sections_md = [], []
    embedded = False
    for title, text, frames, fig_keys in paragraphs:
        h = f'<section><h2>{html.escape(title)}</h2>' + ''.join(f'<p>{html.escape(p)}</p>' for p in text)
        md = f'## {title}\n\n' + '\n\n'.join(text) + '\n\n'
        for frame in frames:
            h += '<div class="table-wrap">' + frame.to_html(index=False, border=0, float_format=lambda n: f'{n:.6g}', na_rep='不适用') + '</div>'
            md += md_table(frame) + '\n\n'
        for key in fig_keys:
            h += figs[key].to_html(full_html=False, include_plotlyjs=not embedded, div_id=f'chart-{key}',
                config=dict(displaylogo=False, responsive=True, scrollZoom=False))
            embedded = True
        sections_html.append(h + '</section>')
        sections_md.append(md)
    links_html = ''.join(f'<li><a href="{url}">{html.escape(title)}</a></li>' for title, url in SOURCES)
    document = '''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Criteo 广告投放增量效果评估</title><style>
*{box-sizing:border-box}body{margin:0;background:#f3f5f7;color:#24364a;font:16px/1.8 "Microsoft YaHei",system-ui,sans-serif}main{max-width:1180px;margin:auto;padding:40px 24px}header{border-top:6px solid #087f8c;padding:24px 0}h1{font-size:32px;line-height:1.4;margin:12px 0}h2{font-size:23px;line-height:1.5;color:#154e57}p{overflow-wrap:anywhere}section{background:#fff;padding:26px 30px;margin:22px 0;border:1px solid #e0e5ea;border-radius:8px}.eyebrow{color:#087f8c;letter-spacing:2px;font-size:13px}.lead{font-size:19px}.note{background:#e9f3f3;padding:12px 16px;border-left:4px solid #087f8c}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.card{background:white;padding:18px;border:1px solid #dce4e8}.card strong{font-size:29px;display:block;color:#087f8c}.card span{font-size:13px}.table-wrap{overflow-x:auto;margin:20px 0}table{border-collapse:collapse;min-width:100%;font-size:13px;white-space:nowrap}th,td{padding:10px;text-align:right;border-bottom:1px solid #e1e6eb}th{background:#eef3f6;color:#284459}td:first-child,th:first-child{text-align:left}a{color:#087f8c}footer{font-size:13px;color:#526377}@media(max-width:700px){main{padding:18px 10px}section{padding:20px 12px}.cards{grid-template-columns:1fr}h1{font-size:26px}.js-plotly-plot{overflow-x:auto}}
</style></head><body><main><header><div class="eyebrow">EXPERIMENT ANALYSIS · CRITEO v2.1 · 2026-12-03</div><h1>广告投放是否带来增量？</h1><p class="lead">基于随机对照实验公开数据的离线评估</p><p class="note">公开样本中观察到正向差异；非均匀抽样使其不能直接代表真实线上增量。</p></header>'''
    document += f'<div class="cards"><div class="card">分析样本<strong>2,000,000</strong><span>全体等概率抽样 · 固定随机种子</span></div><div class="card">访问率差值<strong>+{v.effect_pp:.3f} pp</strong><span>95%CI [{v.ci_low_pp:.3f}, {v.ci_high_pp:.3f}]</span></div><div class="card">转化率差值<strong>+{conv.effect_pp:.3f} pp</strong><span>95%CI [{conv.ci_low_pp:.3f}, {conv.ci_high_pp:.3f}]</span></div></div>'
    document += ''.join(sections_html) + f'<section><h2>来源与方法文档</h2><ul>{links_html}</ul></section><footer>仅本地展示 · 聚合数据 · 图表支持悬停与缩放 · pp=百分点 · 未实施Uplift建模</footer></main></body></html>'
    (out / 'report.html').write_text(document, encoding='utf-8')
    report = '# 基于随机对照实验的广告投放增量效果评估\n\n分析日期：2026-12-03。B01–B05；B06未实施。\n\n' + ''.join(sections_md)
    report += '## 来源\n\n' + '\n'.join(f'- [{title}]({url})' for title, url in SOURCES) + '\n'
    (ROOT / 'docs/实验分析报告.md').write_text(report, encoding='utf-8')
    (ROOT / 'docs/未来实验方案.md').write_text(sections_md[6], encoding='utf-8')
    (ROOT / 'docs/数据说明与质量检查.md').write_text('# 数据说明与质量检查\n\n' + sections_md[1] + sections_md[2] +
        '\n## 字段\n\nf0–f11：匿名数值特征，不能赋予业务语义；treatment：分组，0对照/1实验；visit、conversion：二元事件；exposure：是否实际曝光。没有用户ID、时间戳、收入或成本。\n\n## 完整质量表\n\n' + md_table(tables['quality_checks']) + '\n', encoding='utf-8')
    packages = ['numpy','pandas','scipy','statsmodels','plotly','pyarrow','nbformat','nbclient','ipykernel']
    (ROOT / 'requirements.txt').write_text('\n'.join(f'{p}=={version(p)}' for p in packages) + '\n', encoding='utf-8')
    print(f'Generated portfolio/report.html; {len(figs)} aggregate charts')
    return figs


if __name__ == '__main__':
    build()
