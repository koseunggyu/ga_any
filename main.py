"""GA지사 1그룹 성과지표 클러스터링 & 엑셀 보고서 생성 파이프라인."""
import sys
import numpy as np
from sklearn.decomposition import PCA

sys.path.insert(0, "src")
from load_data import load_filtered_data, METRIC_COLS, DIRECTION, EXPECTED_GROUP1_ROWS
from clustering import winsorize, build_matrix, select_k, choose_best_k, fit_final_model, RANDOM_STATE
from profiling import (
    cluster_sizes,
    compute_cluster_profile,
    compute_zscore_profile,
    oriented_zscore,
    top_signals,
)
import report as report_mod

DATA_PATH = "data/GA지사_성과지표.csv"
OUTPUT_PATH = "output/GA지사_1그룹_클러스터분석_보고서.xlsx"
RUN_DATE = "2026-07-03"

PRODUCTION_METRICS = ["보장성NCEV_가상", "가동5만_가상", "가동20만_가상"]
PERSISTENCY_METRICS = ["유지율_4_가상", "유지율_7_가상", "유지율_13_가상", "유지율_25_37_가상"]
LOSSRATIO_METRICS = ["장기위험손해율_가상", "장기1차년도손해율_가상", "장기2차년도손해율_가상"]
METRIC_GROUPS = {
    "생산성(NCEV/가동)": PRODUCTION_METRICS,
    "유지율": PERSISTENCY_METRICS,
    "손해율": LOSSRATIO_METRICS,
    "실수금률": ["실수금률_가상"],
}


def label_clusters(sizes, oriented_z):
    """N 최대 = 표준형(주력), 생산 z 최고 = 고생산형, 유지율 z 최저 = 저유지율 관리필요형."""
    clusters = list(sizes.index)
    majority = sizes["N"].idxmax()

    prod_avg = oriented_z[PRODUCTION_METRICS].mean(axis=1)
    persist_avg = oriented_z[PERSISTENCY_METRICS].mean(axis=1)

    remaining = [c for c in clusters if c != majority]
    labels = {majority: {"title": "표준형(주력)"}}

    if remaining:
        high_prod = prod_avg.loc[remaining].idxmax()
        labels[high_prod] = {"title": "고생산형"}
        remaining = [c for c in remaining if c != high_prod]

    for c in remaining:
        if persist_avg.loc[c] < -1:
            labels[c] = {"title": "저유지율 관리필요형"}
        else:
            labels[c] = {"title": "특이형"}

    return labels


def main():
    df = load_filtered_data(DATA_PATH)
    assert len(df) == EXPECTED_GROUP1_ROWS, f"1그룹 행 수 불일치: {len(df)}"

    winsorized, bounds = winsorize(df, METRIC_COLS)
    X, scaler = build_matrix(winsorized, METRIC_COLS)

    score_df = select_k(X)
    k = choose_best_k(score_df)
    labels_arr, model = fit_final_model(X, k)
    df = df.copy()
    df["클러스터"] = labels_arr

    assert df["클러스터"].value_counts().sum() == EXPECTED_GROUP1_ROWS
    assert (df["클러스터"].value_counts() > 1).all(), "퇴화 군집(크기 1 이하) 발견"

    sizes = cluster_sizes(df)
    profile = compute_cluster_profile(df, METRIC_COLS)
    zscore = compute_zscore_profile(df, METRIC_COLS)
    oriented_z = oriented_zscore(zscore, DIRECTION)
    signals = top_signals(oriented_z)

    cluster_order = list(sizes.sort_values("N", ascending=False).index)
    labels = label_clusters(sizes, oriented_z)

    for c in cluster_order:
        strengths = ", ".join(f"{m}" for m, _ in signals[c]["strengths"])
        labels[c]["oneliner"] = f"강점: {strengths}"

    # PCA 2D (시각화 전용)
    pca = PCA(n_components=2, random_state=RANDOM_STATE)
    coords = pca.fit_transform(X)
    import pandas as pd

    pca_df = pd.DataFrame({"PC1": coords[:, 0], "PC2": coords[:, 1], "클러스터": df["클러스터"].values})

    raw_with_labels = df[["상호명_가상", "사업단_가상", "조직명_가상", "그룹분류"] + METRIC_COLS + ["클러스터"]].copy()
    raw_with_labels["클러스터명"] = raw_with_labels["클러스터"].map(lambda c: labels[c]["title"])

    all_numeric = df[METRIC_COLS].to_numpy()
    assert np.isfinite(all_numeric).all(), "성과지표에 NaN/inf 존재"

    methodology_lines = [
        "이상치 완화: 11개 성과지표를 각각 1%/99% 분위수로 윈저라이즈(클리핑)하여 극단값이 거리 계산을 왜곡하지 않도록 처리",
        "표준화: RobustScaler(중앙값/IQR 기준)로 스케일을 통일 — 지표 간 단위 차이(NCEV 수천 단위 vs 손해율/유지율 백분율)와 잔존 왜도에 안정적",
        "클러스터링: KMeans(random_state=42, n_init=10), 11개 지표를 모두 표준화된 값 그대로 사용(보장성NCEV·가동5만·가동20만은 상관이 높아 이 요인이 거리에 더 크게 반영될 수 있음)",
        f"k 자동 선택: k=3~6 구간에서 실루엣 점수가 가장 높은 k={k}를 채택(실루엣 {score_df.loc[score_df['k']==k, 'silhouette'].iloc[0]:.3f})",
        "지표 방향성: 보장성NCEV·가동5만·가동20만·실수금률·유지율(4/7/13/25_37)은 높을수록 우수, 장기위험손해율·장기1차/2차년도손해율은 낮을수록 우수로 해석",
    ]

    n1 = cluster_order[0]
    findings = []
    for c in cluster_order:
        strengths = signals[c]["strengths"]
        weaknesses = signals[c]["weaknesses"]
        s_txt = ", ".join(f"{m}({v:+.2f})" for m, v in strengths)
        w_txt = ", ".join(f"{m}({v:+.2f})" for m, v in weaknesses)
        findings.append(
            f"클러스터{c} [{labels[c]['title']}] (N={int(sizes.loc[c,'N'])}, {sizes.loc[c,'비중(%)']:.1f}%): "
            f"상대적 강점 - {s_txt} / 상대적 약점 - {w_txt}"
        )

    ctx = {
        "n_total": EXPECTED_GROUP1_ROWS,
        "k": k,
        "silhouette": float(score_df.loc[score_df["k"] == k, "silhouette"].iloc[0]),
        "run_date": RUN_DATE,
        "methodology_lines": methodology_lines,
        "score_df": score_df,
        "sizes": sizes,
        "cluster_order": cluster_order,
        "labels": labels,
        "findings": findings,
        "metric_cols": METRIC_COLS,
        "profile": profile,
        "direction": DIRECTION,
        "oriented_z": oriented_z,
        "metric_groups": METRIC_GROUPS,
        "pca_df": pca_df,
        "pca_var": pca.explained_variance_ratio_,
        "raw_with_labels": raw_with_labels,
    }

    report_mod.build_workbook(ctx, OUTPUT_PATH)
    print(f"완료: {OUTPUT_PATH}")
    print(sizes)
    for c in cluster_order:
        print(c, labels[c])


if __name__ == "__main__":
    main()
