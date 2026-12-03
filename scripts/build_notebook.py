"""Populate the experiment template and optionally execute with this interpreter."""
import argparse
import sys
import nbformat as nbf
from nbclient import NotebookClient
from jupyter_client import KernelManager
from analysis import ROOT


def build(execute=False):
    path = ROOT / 'notebooks/01_criteo_experiment.ipynb'
    nb = nbf.read(path, as_version=4) if path.exists() else nbf.v4.new_notebook()
    md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
    nb.cells = [
      md('# Criteo 广告投放增量效果评估\n\n真实公开实验数据的离线二次分析。完成 B01–B05，不含 Uplift 建模。分析日期：2026-12-03。\n\n问题：按随机分配标签 treatment 计算的访问与转化差异是否为正？所有结果受发布方非均匀抽样限制，不能直接推断真实线上增量。'),
      md('## 1. 分析前固定口径\n\n使用官方 v2.1、固定 revision 与 SHA256；seed=20261203，全体等概率抽取200万行。主要业务指标 conversion，辅助 visit；预选 f0、f1 分位分群。详见 `docs/analysis_plan.md`。\n\nNotebook 不显示原始行级数据；所有输出表都是聚合结果。'),
      code("from pathlib import Path\nimport sys, json\nROOT = Path.cwd().resolve()\nif not (ROOT / 'scripts').exists():\n    ROOT = ROOT.parent\nassert (ROOT / 'scripts/analysis.py').exists(), '请从项目根目录或 notebooks 目录打开'\nsys.path.insert(0, str(ROOT / 'scripts'))\nimport numpy as np\nimport pandas as pd\nfrom IPython.display import display\nfrom prepare_data import prepare, sha256\nfrom analysis import (counts_for, effects_from_counts, check_quality, feature_balance,\n                      subgroup_analysis, plan_sample_size)\npd.set_option('display.max_columns', 25)"),
      md('## 2. 读取与来源验证\n\n首次运行自动下载固定版本并分块抽样；已有抽样文件则校验 SHA256 后读取。删除本地抽样与清单并重跑 prepare_data.py 可从源文件完整重建。源文件、抽样文件均禁止提交到仓库。'),
      code("if not (ROOT / 'data/interim/sample.parquet').exists():\n    prepare()\nmanifest = json.loads((ROOT / 'data/processed/source_manifest.json').read_text(encoding='utf-8'))\nassert sha256(ROOT / 'data/interim/sample.parquet') == manifest['sample_sha256']\ndf = pd.read_parquet(ROOT / 'data/interim/sample.parquet')\nassert len(df) == manifest['sample_rows'] == 2_000_000\ndisplay(pd.Series({k: manifest[k] for k in ['dataset','revision','source_rows','sample_rows','seed','license']}))"),
      md('## 3. 分组与质量检查\n\n不根据 exposure 重新分组。重复匿名特征不等于同一用户；不做用户级去重。约85%的实验组占比为观察结果，不假定原设计为50:50，也不拿样本比例作为SRM期望比例。'),
      code("counts = counts_for(df)\nquality = check_quality(df, manifest)\nassert df.notna().all().all()\nassert df[['treatment','visit','conversion','exposure']].isin([0,1]).all().all()\ndisplay(counts)\ndisplay(quality.tail(10))"),
      md('## 4. 主要指标差异\n\n比例=事件数/随机分配组人数。差值=实验比例−对照比例。\n\n组内采用Wilson区间，差值采用Newcombe区间，均为逐项95%CI；双侧pooled Z检验，稀有事件分支用Fisher检验。两项主比较补充Holm校正。效应表单位为百分点，relative_lift_pct是相对百分比。'),
      code("effects = effects_from_counts(counts)\ndisplay(effects[['metric','n_control','n_treatment','events_control','events_treatment',\n                 'rate_control','rate_treatment','effect_pp','ci_low_pp','ci_high_pp',\n                 'relative_lift_pct','p_value','p_holm_2metrics']])\nfull_effects = effects_from_counts(pd.read_csv(ROOT / 'data/processed/full_population_counts.csv'))\ndisplay(full_effects[['metric','effect_pp','ci_low_pp','ci_high_pp','log10_p_value']])"),
      md('访问率差值约+1.055个百分点；转化差值约+0.110个百分点。区间均高于零。全量方向一致，但全量含抽样样本，不能称为独立验证。极小p值用log10_p_value保留数值信息。'),
      md('## 5. 特征平衡\n\nSMD=(实验均值−对照均值)/sqrt((实验方差+对照方差)/2)。0.1只是经验参考线。匿名特征不赋予年龄、收入等含义；均值平衡不能排除原始抽样选择偏差。'),
      code("balance = feature_balance(df)\ndisplay(balance)\nprint('最大 |SMD|:', balance.abs_smd.max())"),
      md('## 6. 预选特征的探索性分群\n\n按合并样本分位边界分组，重复边界合并。f0形成3组；f1仅形成1组，不能用于异质性判断。保留退化分箱信息，不重新挑选好看的特征。\n\n分群×指标共8项比较采用BH FDR；4项计划异质性检验采用Holm（不可估计项按p=1计入）。组间风险差Q检验为大样本近似，不能代替新数据中的预注册交互检验。'),
      code("subgroups, boundaries, heterogeneity = subgroup_analysis(df)\ndisplay(boundaries)\ndisplay(subgroups[['feature','group','metric','n_control','n_treatment','events_control','events_treatment',\n                   'effect_pp','ci_low_pp','ci_high_pp','p_bh_all_subgroups']])\ndisplay(heterogeneity)"),
      md('f0低值区间的绝对访问和转化差值较大，高值区间的相对提升可能较大。绝对差值与相对差值不能混为一谈。分层间存在差异线索，但匿名特征不能直接成为业务投放规则。'),
      md('## 7. 未来实验样本量\n\n独立用户1:1分配，假设基线0.2%、双侧α=0.05、功效80%；10%相对MDE等于0.02个百分点。此处基线是方案假设，不是线上事实。计算先求所需有效样本，再除以0.9预留10%无效样本。'),
      code("planning = plan_sample_size()\ndisplay(planning)"),
      md('10%相对MDE需要每组822,399个有效用户；预留10%后总入组1,827,554人。上线前重估真实基线、流量和成本，预注册停止规则、窗口与护栏。无日流量数据，不估计完成天数。'),
      md('## 8. 导出同一份统计结果与离线图表\n\n只输出聚合CSV、中文Markdown报告和内嵌Plotly的HTML。不部署服务、不发布原始数据。'),
      code("outputs = dict(group_counts=counts, main_effects=effects, full_population_effects=full_effects,\n               quality_checks=quality, feature_balance=balance, subgroup_effects=subgroups,\n               subgroup_boundaries=boundaries, heterogeneity_tests=heterogeneity, sample_size_plan=planning)\nfor name, frame in outputs.items():\n    frame.to_csv(ROOT / 'data/processed' / f'{name}.csv', index=False, encoding='utf-8-sig')\nfrom build_report import build\nfigures = build()\nfigures['effects'].show(renderer='plotly_mimetype')"),
      md('## 9. 核验与结论边界\n\n数据检查、公式边界检查与结果对账必须通过。报告显著差异不代表已实现业务增长；无成本数据不计算ROI；无实验ID和用户ID无法做聚类校正。B06未实施。'),
      code("from test_analysis import main as self_check\nself_check()\nassert counts.n.sum() == len(df)\nfor feature in ['f0','f1']:\n    for metric in ['visit','conversion']:\n        block = subgroups[(subgroups.feature == feature) & (subgroups.metric == metric)]\n        overall = effects.set_index('metric').loc[metric]\n        for col in ['n_control','n_treatment','events_control','events_treatment']:\n            assert block[col].sum() == overall[col]\nassert (effects.ci_low_pp <= effects.effect_pp).all()\nassert (effects.effect_pp <= effects.ci_high_pp).all()\nprint('PASS: main totals, subgroup totals, intervals, report export')"),
      md('## 来源\n\n- [Criteo官方数据说明与勘误](https://ailab.criteo.com/criteo-uplift-prediction-dataset/)\n- [固定版本数据卡](https://huggingface.co/datasets/criteo/criteo-uplift/blob/2424920019e49d52d72c13ac1143ec5d53af276b/README.md)\n- Diemert E., Betlei A., Renaudin C., Amini M.-R. (2018). *A Large Scale Benchmark for Uplift Modeling*. AdKDD.\n\n数据许可：CC-BY-NC-SA-4.0。脚本、Notebook与报告由AI辅助生成并实际执行，使用者应理解后再用于面试陈述。'),
    ]
    nb.metadata.kernelspec = {'display_name':'Python 3 (Criteo)', 'language':'python', 'name':'python3'}
    nb.metadata.language_info = {'name':'python','version':sys.version.split()[0]}
    nbf.validate(nb)
    nbf.write(nb, path)
    if execute:
        km = KernelManager(kernel_name='python3')
        km.kernel_spec.argv[0] = sys.executable
        client = NotebookClient(nb, km=km, timeout=600, resources={'metadata': {'path':str(ROOT)}})
        client.execute()
        nbf.write(nb, path)
        errors = [o for c in nb.cells if c.cell_type == 'code' for o in c.get('outputs',[]) if o.output_type == 'error']
        assert not errors
        print(f'PASS: executed {sum(c.cell_type == "code" for c in nb.cells)} code cells without errors')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    build(parser.parse_args().execute)
