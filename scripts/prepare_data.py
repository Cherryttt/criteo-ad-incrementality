"""Download pinned Criteo v2.1 and sample uniformly over ALL source rows."""
from pathlib import Path
import hashlib
import json
import urllib.request
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REVISION = '2424920019e49d52d72c13ac1143ec5d53af276b'
FILENAME = 'criteo-research-uplift-v2.1.csv.gz'
URL = f'https://huggingface.co/datasets/criteo/criteo-uplift/resolve/{REVISION}/{FILENAME}?download=true'
SHA256 = '2716e1bf0fd157a93b5bf86924d9088419dfbac2022c6cd90030220634f616dc'
N_SOURCE, N_SAMPLE, SEED = 13_979_592, 2_000_000, 20261203
FEATURES = [f'f{i}' for i in range(12)]
LABELS = ['treatment', 'conversion', 'visit', 'exposure']


def sha256(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def download():
    path = ROOT / 'data/raw' / FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        partial = path.with_suffix('.part')
        # Never promote an interrupted or corrupt download to the source filename.
        with urllib.request.urlopen(URL, timeout=120) as src, partial.open('wb') as dst:
            total = 0
            while block := src.read(4 * 1024 * 1024):
                dst.write(block)
                total += len(block)
                if total // (32 * 1024 * 1024) != (total - len(block)) // (32 * 1024 * 1024):
                    print(f'Downloaded {total / 1024**2:.0f} MiB', flush=True)
        if sha256(partial) != SHA256:
            raise ValueError('Downloaded source SHA256 mismatch')
        partial.replace(path)
    if sha256(path) != SHA256:
        raise ValueError('Local source SHA256 mismatch; do not use altered data')
    return path


def prepare():
    path = download()
    (ROOT / 'data/interim').mkdir(parents=True, exist_ok=True)
    (ROOT / 'data/processed').mkdir(parents=True, exist_ok=True)
    chosen = np.sort(np.random.Generator(np.random.PCG64(SEED)).choice(N_SOURCE, N_SAMPLE, replace=False))
    parts, offset, grouped = [], 0, []
    missing = pd.Series(0, index=FEATURES + LABELS, dtype='int64')
    invalid = pd.Series(0, index=LABELS, dtype='int64')
    nonfinite = pd.Series(0, index=FEATURES, dtype='int64')
    inconsistent = 0
    for chunk in pd.read_csv(path, chunksize=250_000):
        if set(chunk.columns) != set(FEATURES + LABELS):
            raise ValueError(f'Unexpected schema: {chunk.columns.tolist()}')
        missing += chunk.isna().sum()
        invalid += (~chunk[LABELS].isin([0, 1])).sum()
        nonfinite += (~np.isfinite(chunk[FEATURES])).sum()
        inconsistent += int(((chunk.conversion == 1) & (chunk.visit == 0)).sum())
        grouped.append(chunk.groupby('treatment').agg(n=('visit', 'size'), visit=('visit', 'sum'), conversion=('conversion', 'sum'), exposure=('exposure', 'sum')))
        lo, hi = np.searchsorted(chosen, [offset, offset + len(chunk)])
        parts.append(chunk.iloc[chosen[lo:hi] - offset].copy())
        offset += len(chunk)
        if offset % 2_000_000 == 0:
            print(f'Scanned {offset:,} rows', flush=True)
    if offset != N_SOURCE or missing.sum() or invalid.sum() or nonfinite.sum():
        raise ValueError(f'Source validation failed: n={offset}, missing={missing.to_dict()}, invalid={invalid.to_dict()}')
    sample = pd.concat(parts, ignore_index=True)
    if len(sample) != N_SAMPLE:
        raise ValueError('Incomplete sample')
    for col in LABELS:
        sample[col] = sample[col].astype('int8')
    target = ROOT / 'data/interim/sample.parquet'
    sample.to_parquet(target, index=False)
    full = pd.concat(grouped).groupby(level=0).sum().reset_index()
    full.to_csv(ROOT / 'data/processed/full_population_counts.csv', index=False)
    metadata = dict(dataset='Criteo Uplift v2.1', revision=REVISION, url=URL,
                    source_sha256=SHA256, source_bytes=path.stat().st_size, source_rows=offset,
                    sample_rows=len(sample), seed=SEED, sampling='SRS without replacement over all source rows; NumPy PCG64',
                    sample_sha256=sha256(target), sample_index_sha256=hashlib.sha256(chosen.astype('<i8').tobytes()).hexdigest(),
                    license='CC-BY-NC-SA-4.0', analysis_date='2026-12-03',
                    source_missing=missing.to_dict(), source_invalid_binary=invalid.to_dict(),
                    source_nonfinite_features=nonfinite.to_dict(), source_conversion_without_visit=inconsistent,
                    columns=sample.dtypes.astype(str).to_dict())
    (ROOT / 'data/processed/source_manifest.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'source_rows': offset, 'sample_rows': len(sample), 'counts': full.to_dict('records')}, indent=2), flush=True)


if __name__ == '__main__':
    prepare()
