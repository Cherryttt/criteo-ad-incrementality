"""Aggregate ITT-style comparisons on the published, sampled benchmark."""
from pathlib import Path
import json
import math
import numpy as np
import pandas as pd
from scipy import stats, optimize
from statsmodels.stats.proportion import (proportion_confint, confint_proportions_2indep,
                                         proportions_ztest, power_proportions_2indep)
from statsmodels.stats.multitest import multipletests
from prepare_data import ROOT, FEATURES, LABELS, N_SAMPLE, sha256


def compare_rates(events_c, n_c, events_t, n_t):
    """Control FIRST; effect always treatment minus control; units are pp."""
    values = (events_c, n_c, events_t, n_t)
    if any(not np.isfinite(x) or int(x) != x for x in values):
        raise ValueError('Counts must be finite integers')
    if n_c <= 0 or n_t <= 0 or not 0 <= events_c <= n_c or not 0 <= events_t <= n_t:
        raise ValueError('Invalid event counts or denominators')
    p_c, p_t = events_c / n_c, events_t / n_t
    low, high = confint_proportions_2indep(events_t, n_t, events_c, n_c, method='newcomb', compare='diff', alpha=0.05)
    table = [[events_t, n_t - events_t], [events_c, n_c - events_c]]
    if min(np.asarray(table).ravel()) < 5:
        p_value = stats.fisher_exact(table).pvalue
        z, method = np.nan, 'Fisher exact (two-sided)'
    else:
        z, p_value = proportions_ztest([events_t, events_c], [n_t, n_c], alternative='two-sided')
        method = 'Pooled proportion Z (two-sided)'
    c_lo, c_hi = proportion_confint(events_c, n_c, method='wilson')
    t_lo, t_hi = proportion_confint(events_t, n_t, method='wilson')
    return dict(n_control=int(n_c), n_treatment=int(n_t), events_control=int(events_c), events_treatment=int(events_t),
                rate_control=p_c, rate_treatment=p_t, control_ci_low=c_lo, control_ci_high=c_hi,
                treatment_ci_low=t_lo, treatment_ci_high=t_hi, effect_pp=(p_t-p_c)*100,
                ci_low_pp=low*100, ci_high_pp=high*100,
                relative_lift_pct=(p_t/p_c-1)*100 if p_c else np.nan,
                p_value=float(p_value), log10_p_value=float((np.log(2)+stats.norm.logsf(abs(z)))/np.log(10)) if np.isfinite(z) else (np.log10(p_value) if p_value else -np.inf), z_statistic=z, test=method,
                ci_method='Newcombe-Wilson 95%, pointwise',
                variance_diff=p_t*(1-p_t)/n_t+p_c*(1-p_c)/n_c)


def effects_from_counts(counts):
    c, t = counts.set_index('treatment').loc[[0, 1]].to_dict('records')
    result = pd.DataFrame([dict(metric=m, **compare_rates(c[m], c['n'], t[m], t['n'])) for m in ['visit', 'conversion']])
    result['p_holm_2metrics'] = multipletests(result.p_value, method='holm')[1]
    return result


def counts_for(df):
    return df.groupby('treatment').agg(n=('visit', 'size'), visit=('visit', 'sum'),
                                      conversion=('conversion', 'sum'), exposure=('exposure', 'sum')).reset_index()


def check_quality(df, manifest):
    rows = []
    for col in FEATURES + LABELS:
        rows.append(dict(check=f'{col}: missing', scope='sample', value=int(df[col].isna().sum()), interpretation='must be 0'))
    for col in LABELS:
        rows.append(dict(check=f'{col}: non-binary', scope='sample', value=int((~df[col].isin([0, 1])).sum()), interpretation='must be 0'))
    rows.extend([
        dict(check='source row count', scope='full source', value=manifest['source_rows'], interpretation='verified against pinned version'),
        dict(check='source missing cells', scope='full source', value=sum(manifest['source_missing'].values()), interpretation='must be 0'),
        dict(check='source invalid binary cells', scope='full source', value=sum(manifest['source_invalid_binary'].values()), interpretation='must be 0'),
        dict(check='source nonfinite feature cells', scope='full source', value=sum(manifest['source_nonfinite_features'].values()), interpretation='must be 0'),
        dict(check='source conversion without visit', scope='full source', value=manifest['source_conversion_without_visit'], interpretation='diagnostic; not silently removed'),
        dict(check='sample rows', scope='sample', value=len(df), interpretation='fixed simple random sample'),
        dict(check='identical feature rows after first', scope='sample', value=int(df.duplicated(FEATURES).sum()), interpretation='not evidence of duplicate users; all retained'),
        dict(check='identical complete rows after first', scope='sample', value=int(df.duplicated().sum()), interpretation='no user ID; all retained'),
        dict(check='conversion without visit', scope='sample', value=int(((df.conversion == 1) & (df.visit == 0)).sum()), interpretation='diagnostic; not silently removed'),
        dict(check='control with exposure', scope='sample', value=int(((df.treatment == 0) & (df.exposure == 1)).sum()), interpretation='diagnostic; not used to redefine groups'),
    ])
    return pd.DataFrame(rows)


def feature_balance(df):
    c, t = df.loc[df.treatment == 0, FEATURES], df.loc[df.treatment == 1, FEATURES]
    scale = np.sqrt((c.var(ddof=1) + t.var(ddof=1))/2)
    result = pd.DataFrame(dict(mean_control=c.mean(), mean_treatment=t.mean(), sd_control=c.std(), sd_treatment=t.std()))
    result['smd'] = (t.mean()-c.mean()) / scale.replace(0, np.nan)
    result['abs_smd'] = result.smd.abs()
    return result.rename_axis('feature').reset_index()


def subgroup_analysis(df):
    rows, boundaries = [], []
    for feature in ['f0', 'f1']:
        groups, edges = pd.qcut(df[feature], 4, retbins=True, duplicates='drop')
        for i, interval in enumerate(groups.cat.categories):
            sub = df.loc[groups == interval]
            if sub.treatment.nunique() < 2:
                raise ValueError(f'Empty treatment arm in {feature} {interval}')
            boundaries.append(dict(feature=feature, group=f'Q{i+1}', lower=float(edges[i]), upper=float(edges[i+1]),
                                   include_lower=(i == 0), n=len(sub)))
            for r in effects_from_counts(counts_for(sub)).to_dict('records'):
                rows.append(dict(feature=feature, group=f'Q{i+1}', **r))
    results = pd.DataFrame(rows).drop(columns='p_holm_2metrics')
    results['p_bh_all_subgroups'] = multipletests(results.p_value, method='fdr_bh')[1]
    heterogeneity = []
    for (feature, metric), block in results.groupby(['feature', 'metric']):
        # ponytail: inverse-variance Q is an asymptotic diagnostic; use a prespecified interaction model for confirmation.
        adequate = (block[['events_control', 'events_treatment']].min().min() >= 5 and (block.variance_diff > 0).all())
        if adequate and len(block) > 1:
            weights = 1 / block.variance_diff
            effects = block.effect_pp / 100
            pooled = np.average(effects, weights=weights)
            q = float(np.sum(weights*(effects-pooled)**2))
            p = float(stats.chi2.sf(q, len(block)-1))
        else:
            q, p = np.nan, np.nan
        heterogeneity.append(dict(feature=feature, metric=metric, q_statistic=q, df=len(block)-1,
                                  p_heterogeneity=p, method='inverse-variance risk-difference Q; asymptotic'))
    het = pd.DataFrame(heterogeneity)
    valid = het.p_heterogeneity.notna()
    het['p_holm_heterogeneity'] = multipletests(het.p_heterogeneity.fillna(1), method='holm')[1]
    het.loc[~valid, 'p_holm_heterogeneity'] = np.nan
    return results, pd.DataFrame(boundaries), het


def plan_sample_size():
    rows = []
    p0, alpha, target = 0.002, 0.05, 0.8
    for lift in [5, 10, 15, 20]:
        delta = p0 * lift / 100
        def power(n):
            return float(power_proportions_2indep(delta, p0, n, ratio=1, alpha=alpha,
                                                 alternative='two-sided', return_results=False))
        n = math.ceil(optimize.brentq(lambda n: power(n)-target, 10, 1e9))
        rows.append(dict(baseline_assumption=p0, relative_mde_pct=lift, absolute_mde_pp=delta*100,
                         alpha=alpha, target_power=target, allocation_treatment=0.5, n_per_arm=n,
                         total_n=2*n, n_per_arm_with_10pct_loss=math.ceil(n/0.9),
                         total_with_10pct_loss=2*math.ceil(n/0.9), achieved_power=power(n)))
    return pd.DataFrame(rows)


def run_analysis():
    manifest = json.loads((ROOT / 'data/processed/source_manifest.json').read_text(encoding='utf-8'))
    source = ROOT / 'data/interim/sample.parquet'
    if sha256(source) != manifest['sample_sha256']:
        raise ValueError('Sample hash mismatch')
    df = pd.read_parquet(source)
    if len(df) != N_SAMPLE or set(df.columns) != set(FEATURES + LABELS):
        raise ValueError('Sample count/schema mismatch')
    if df.isna().any().any() or (~df[LABELS].isin([0, 1])).any().any() or not np.isfinite(df[FEATURES]).all().all():
        raise ValueError('Invalid sample values')
    counts = counts_for(df)
    subgroups, edges, het = subgroup_analysis(df)
    outputs = dict(group_counts=counts, main_effects=effects_from_counts(counts),
                   full_population_effects=effects_from_counts(pd.read_csv(ROOT / 'data/processed/full_population_counts.csv')),
                   quality_checks=check_quality(df, manifest), feature_balance=feature_balance(df),
                   subgroup_effects=subgroups, subgroup_boundaries=edges, heterogeneity_tests=het,
                   sample_size_plan=plan_sample_size())
    for name, frame in outputs.items():
        frame.to_csv(ROOT / 'data/processed' / f'{name}.csv', index=False, encoding='utf-8-sig')
    print(outputs['main_effects'][['metric', 'n_control', 'n_treatment', 'effect_pp', 'ci_low_pp', 'ci_high_pp', 'p_value']].to_string(index=False))
    return outputs


if __name__ == '__main__':
    run_analysis()
