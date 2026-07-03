"""전처리(윈저라이즈+RobustScaler), k 자동선택, KMeans 학습."""
import numpy as np
import pandas as pd
from sklearn.preprocessing import RobustScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

RANDOM_STATE = 42
N_INIT = 10
K_RANGE = range(3, 7)  # k = 3, 4, 5, 6


def winsorize(df, cols, lower_q=0.01, upper_q=0.99):
    """지표별 1%/99% 분위수로 클리핑해 극단 이상치를 완화한다."""
    clipped = df.copy()
    bounds = {}
    for col in cols:
        lo = df[col].quantile(lower_q)
        hi = df[col].quantile(upper_q)
        clipped[col] = df[col].clip(lo, hi)
        bounds[col] = (lo, hi)
    return clipped, bounds


def build_matrix(winsorized_df, metric_cols):
    """윈저라이즈된 11개 지표를 RobustScaler로 표준화해 클러스터링 입력 행렬을 만든다."""
    scaler = RobustScaler()
    X = scaler.fit_transform(winsorized_df[metric_cols].to_numpy())
    return X, scaler


def select_k(X, k_range=K_RANGE, random_state=RANDOM_STATE, n_init=N_INIT):
    """k별 inertia/실루엣 점수를 계산해 표로 반환한다."""
    rows = []
    for k in k_range:
        km = KMeans(n_clusters=k, random_state=random_state, n_init=n_init)
        labels = km.fit_predict(X)
        sil = silhouette_score(X, labels)
        rows.append({"k": k, "inertia": km.inertia_, "silhouette": sil})
    return pd.DataFrame(rows)


def choose_best_k(score_df):
    return int(score_df.loc[score_df["silhouette"].idxmax(), "k"])


def fit_final_model(X, k, random_state=RANDOM_STATE, n_init=N_INIT):
    km = KMeans(n_clusters=k, random_state=random_state, n_init=n_init)
    labels = km.fit_predict(X)
    return labels, km
