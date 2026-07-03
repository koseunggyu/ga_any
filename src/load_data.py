"""CSV 로드 및 1그룹 필터링."""
import pandas as pd

ID_COLS = ["상호명_가상", "사업단_가상", "조직명_가상"]
GROUP_COL = "그룹분류"
GROUP_FILTER = "1그룹"

METRIC_COLS = [
    "보장성NCEV_가상",
    "가동5만_가상",
    "가동20만_가상",
    "실수금률_가상",
    "장기위험손해율_가상",
    "장기1차년도손해율_가상",
    "장기2차년도손해율_가상",
    "유지율_4_가상",
    "유지율_7_가상",
    "유지율_13_가상",
    "유지율_25_37_가상",
]

# +1: 높을수록 좋음, -1: 낮을수록 좋음
DIRECTION = {
    "보장성NCEV_가상": 1,
    "가동5만_가상": 1,
    "가동20만_가상": 1,
    "실수금률_가상": 1,
    "장기위험손해율_가상": -1,
    "장기1차년도손해율_가상": -1,
    "장기2차년도손해율_가상": -1,
    "유지율_4_가상": 1,
    "유지율_7_가상": 1,
    "유지율_13_가상": 1,
    "유지율_25_37_가상": 1,
}

EXPECTED_GROUP1_ROWS = 472


def load_filtered_data(path, group=GROUP_FILTER):
    df = pd.read_csv(path, encoding="cp949")

    missing = set(ID_COLS + [GROUP_COL] + METRIC_COLS) - set(df.columns)
    if missing:
        raise ValueError(f"CSV에 필요한 컬럼이 없습니다: {missing}")

    filtered = df[df[GROUP_COL] == group].reset_index(drop=True)

    if filtered[METRIC_COLS].isna().any().any():
        raise ValueError("성과지표 컬럼에 결측치가 존재합니다.")
    if filtered.duplicated(subset=ID_COLS).any():
        raise ValueError("key 컬럼(상호명/사업단/조직명) 기준 중복 행이 존재합니다.")

    return filtered
