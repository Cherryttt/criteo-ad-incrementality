"""Small runnable checks; synthetic counts test formulas, never enter reports."""
from analysis import compare_rates, plan_sample_size
import numpy as np


def verify_artifacts():
    import json
    import re
    import nbformat
    import pandas as pd
    from scipy import stats
    from analysis import ROOT
    from prepare_data import sha256
    manifest = json.loads((ROOT / 'data/processed/source_manifest.json').read_text(encoding='utf-8'))
    assert sha256(ROOT / 'data/interim/sample.parquet') == manifest['sample_sha256']
    raw = pd.read_parquet(ROOT / 'data/interim/sample.parquet', columns=['treatment','visit','conversion'])
    effects = pd.read_csv(ROOT / 'data/processed/main_effects.csv').set_index('metric')
    sub = pd.read_csv(ROOT / 'data/processed/subgroup_effects.csv')
    for metric, r in effects.iterrows():
        a, b = raw.loc[raw.treatment == 0, metric], raw.loc[raw.treatment == 1, metric]
        assert (len(a), len(b), int(a.sum()), int(b.sum())) == (r.n_control, r.n_treatment, r.events_control, r.events_treatment)
        pooled = (a.sum()+b.sum())/(len(a)+len(b))
        z = (b.mean()-a.mean())/np.sqrt(pooled*(1-pooled)*(1/len(a)+1/len(b)))
        assert np.isclose(r.z_statistic, z)
        assert np.isclose(r.p_value, 2*stats.norm.sf(abs(z)), rtol=1e-10, atol=0)
        assert np.isclose(r.effect_pp, (b.mean()-a.mean())*100)
        for feature in ['f0','f1']:
            block = sub[(sub.feature == feature) & (sub.metric == metric)]
            for col in ['n_control','n_treatment','events_control','events_treatment']:
                assert block[col].sum() == r[col]
    doc = (ROOT / 'portfolio/report.html').read_text(encoding='utf-8')
    assert len(re.findall(r'id="chart-', doc)) == 7
    assert not re.search(r'<script\b[^>]*\bsrc=', doc)
    nb = nbformat.read(ROOT / 'notebooks/01_criteo_experiment.ipynb', as_version=4)
    nbformat.validate(nb)
    cells = [c for c in nb.cells if c.cell_type == 'code']
    assert [c.execution_count for c in cells] == list(range(1,len(cells)+1))
    assert not any(o.output_type == 'error' for c in cells for o in c.outputs)
    print('PASS: sample SHA256, independent rate/Z reconciliation, subgroup totals, 7 embedded charts, executed notebook')

def main():
    result = compare_rates(100, 1000, 120, 1000)
    assert np.isclose(result['effect_pp'], 2)
    assert np.isclose(result['relative_lift_pct'], 20)
    assert result['ci_low_pp'] < 2 < result['ci_high_pp']
    reverse = compare_rates(120, 1000, 100, 1000)
    assert np.isclose(reverse['effect_pp'], -2)
    assert np.isclose(reverse['ci_low_pp'], -result['ci_high_pp'])
    zero = compare_rates(0, 100, 0, 100)
    assert zero['p_value'] == 1 and np.isnan(zero['relative_lift_pct'])
    assert zero['ci_low_pp'] < 0 < zero['ci_high_pp']
    rare = compare_rates(1, 100, 5, 100)
    assert rare['test'] == 'Fisher exact (two-sided)'
    for args in [(2, 1, 0, 10), (0, 0, 1, 10), (-1, 10, 1, 10)]:
        try:
            compare_rates(*args)
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid counts accepted')
    plan = plan_sample_size()
    central = plan.loc[plan.relative_mde_pct == 10].iloc[0]
    assert 800_000 < central.n_per_arm < 900_000
    assert central.achieved_power >= 0.8
    assert plan.n_per_arm.is_monotonic_decreasing
    print('PASS: effect sign, interval symmetry, sparse/zero events, invalid inputs, planning power')

if __name__ == '__main__':
    main()
    import sys
    if '--artifacts' in sys.argv:
        verify_artifacts()
