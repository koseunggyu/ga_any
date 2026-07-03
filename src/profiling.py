"""클러스터별 평균/z-score/특징 랭킹 계산."""
import pandas as pd


def cluster_sizes(df, cluster_col="클러스터"):
    sizes = df[cluster_col].value_counts().sort_index()
    pct = (sizes / len(df) * 100).round(1)
    return pd.DataFrame({"N": sizes, "비중(%)": pct})


def compute_cluster_profile(df, metric_cols, cluster_col="클러스터"):
    """클러스터별 원지표 평균 + 전체 평균 행을 포함한 표."""
    profile = df.groupby(cluster_col)[metric_cols].mean()
    profile.loc["전체평균"] = df[metric_cols].mean()
    return profile


def compute_zscore_profile(df, metric_cols, cluster_col="클러스터"):
    """population mean/std 기준 클러스터별 z-score (원본 방향, 부호 반전 없음)."""
    pop_mean = df[metric_cols].mean()
    pop_std = df[metric_cols].std()
    cluster_means = df.groupby(cluster_col)[metric_cols].mean()
    z = (cluster_means - pop_mean) / pop_std
    return z


def oriented_zscore(zscore_df, direction_map):
    """방향(direction_map)을 반영해 '높을수록 좋음'으로 통일한 우수도 z-score."""
    oriented = zscore_df.copy()
    for col, direction in direction_map.items():
        oriented[col] = zscore_df[col] * direction
    return oriented


def top_signals(oriented_z_df, top_n=2):
    """클러스터별 강점/약점 top_n 지표명을 반환."""
    signals = {}
    for cluster in oriented_z_df.index:
        row = oriented_z_df.loc[cluster].sort_values(ascending=False)
        strengths = list(row.head(top_n).items())
        weaknesses = list(row.tail(top_n).items())
        signals[cluster] = {"strengths": strengths, "weaknesses": weaknesses}
    return signals
