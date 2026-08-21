import streamlit as st
import pandas as pd
import plotly.express as px
import io


# =========================================================
# 페이지 설정
# =========================================================
st.set_page_config(
    page_title="업무지원 요청 현황",
    page_icon="📊",
    layout="wide"
)

st.title("📊 업무지원 요청 현황 대시보드")
st.caption("CSV 파일을 업로드하면 업무지원 요청 데이터를 자동으로 시각화합니다.")


# =========================================================
# CSV 파일 읽기
# =========================================================
@st.cache_data
def load_csv(file_bytes):

    encodings = [
        "utf-8-sig",
        "utf-8",
        "cp949",
        "euc-kr"
    ]

    for encoding in encodings:
        try:
            df = pd.read_csv(
                io.BytesIO(file_bytes),
                encoding=encoding
            )

            return df, encoding

        except Exception:
            continue

    return None, None


# =========================================================
# 필수 컬럼
# =========================================================
REQUIRED_COLUMNS = [
    "request_id",
    "request_date",
    "category",
    "summary",
    "urgency",
    "status",
    "ai_handling"
]


# =========================================================
# 파일 업로드
# =========================================================
uploaded_file = st.file_uploader(
    "업무지원 요청 CSV 파일을 업로드하세요.",
    type=["csv"]
)


if uploaded_file is None:

    st.info(
        "👆 CSV 파일을 업로드하면 대시보드가 표시됩니다."
    )

    st.markdown(
        """
        **필요한 CSV 컬럼**

        - `request_id` : 요청번호
        - `request_date` : 접수일
        - `category` : 업무분류
        - `summary` : 요청내용
        - `urgency` : 긴급도
        - `status` : 처리상태
        - `ai_handling` : AI 처리기준
        """
    )

    st.stop()


# =========================================================
# 데이터 불러오기
# =========================================================
file_bytes = uploaded_file.getvalue()

df, encoding = load_csv(file_bytes)


if df is None:

    st.error(
        "CSV 파일을 읽지 못했습니다. "
        "파일 인코딩 또는 CSV 형식을 확인해주세요."
    )

    st.stop()


# =========================================================
# 컬럼 검증
# =========================================================
missing_columns = [
    col
    for col in REQUIRED_COLUMNS
    if col not in df.columns
]


if missing_columns:

    st.error(
        "필수 컬럼이 없습니다: "
        + ", ".join(missing_columns)
    )

    st.write("현재 파일의 컬럼")

    st.code(
        ", ".join(df.columns)
    )

    st.stop()


# =========================================================
# 데이터 전처리
# =========================================================
df["request_date"] = pd.to_datetime(
    df["request_date"],
    errors="coerce"
)

# 날짜 변환에 실패한 행 제거
df = df.dropna(
    subset=["request_date"]
).copy()


# 요일
weekday_map = {
    0: "월",
    1: "화",
    2: "수",
    3: "목",
    4: "금",
    5: "토",
    6: "일"
}

df["weekday"] = (
    df["request_date"]
    .dt.dayofweek
    .map(weekday_map)
)


# 월
df["month"] = (
    df["request_date"]
    .dt.strftime("%Y-%m")
)


# 주차 시작일
df["week_start"] = (
    df["request_date"]
    - pd.to_timedelta(
        df["request_date"].dt.weekday,
        unit="D"
    )
)

df["week_label"] = (
    df["week_start"]
    .dt.strftime("%m/%d")
)


# =========================================================
# 사이드바 필터
# =========================================================
st.sidebar.header("🔎 데이터 필터")


# ---------------------------------------------------------
# 기간 필터
# ---------------------------------------------------------
min_date = df["request_date"].min().date()
max_date = df["request_date"].max().date()


date_range = st.sidebar.date_input(
    "접수 기간",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)


# ---------------------------------------------------------
# 업무분류 필터
# ---------------------------------------------------------
categories = sorted(
    df["category"]
    .dropna()
    .unique()
    .tolist()
)

selected_categories = st.sidebar.multiselect(
    "업무분류",
    categories,
    default=categories
)


# ---------------------------------------------------------
# 상태 필터
# ---------------------------------------------------------
statuses = sorted(
    df["status"]
    .dropna()
    .unique()
    .tolist()
)

selected_statuses = st.sidebar.multiselect(
    "처리상태",
    statuses,
    default=statuses
)


# ---------------------------------------------------------
# 긴급도 필터
# ---------------------------------------------------------
urgency_order = [
    urgency
    for urgency in ["상", "보통", "하"]
    if urgency in df["urgency"].unique()
]

selected_urgency = st.sidebar.multiselect(
    "긴급도",
    urgency_order,
    default=urgency_order
)


# ---------------------------------------------------------
# AI 처리기준 필터
# ---------------------------------------------------------
ai_types = sorted(
    df["ai_handling"]
    .dropna()
    .unique()
    .tolist()
)

selected_ai = st.sidebar.multiselect(
    "AI 처리기준",
    ai_types,
    default=ai_types
)


# =========================================================
# 필터 적용
# =========================================================
filtered_df = df.copy()


if len(date_range) == 2:

    start_date = pd.Timestamp(
        date_range[0]
    )

    end_date = pd.Timestamp(
        date_range[1]
    )

    filtered_df = filtered_df[
        (
            filtered_df["request_date"]
            >= start_date
        )
        &
        (
            filtered_df["request_date"]
            <= end_date
        )
    ]


filtered_df = filtered_df[
    filtered_df["category"]
    .isin(selected_categories)
]


filtered_df = filtered_df[
    filtered_df["status"]
    .isin(selected_statuses)
]


filtered_df = filtered_df[
    filtered_df["urgency"]
    .isin(selected_urgency)
]


filtered_df = filtered_df[
    filtered_df["ai_handling"]
    .isin(selected_ai)
]


# =========================================================
# 필터 결과 확인
# =========================================================
if filtered_df.empty:

    st.warning(
        "현재 필터 조건에 해당하는 데이터가 없습니다."
    )

    st.stop()


# =========================================================
# KPI 계산
# =========================================================
total_count = len(filtered_df)

completed_count = (
    filtered_df["status"]
    .eq("완료")
    .sum()
)

unfinished_count = (
    filtered_df["status"]
    .ne("완료")
    .sum()
)

urgent_unfinished_count = (
    (
        filtered_df["urgency"].eq("상")
    )
    &
    (
        filtered_df["status"].ne("완료")
    )
).sum()


completion_rate = (
    completed_count / total_count * 100
    if total_count > 0
    else 0
)


# =========================================================
# KPI 표시
# =========================================================
st.subheader("📌 요청 현황")


col1, col2, col3, col4, col5 = st.columns(5)


col1.metric(
    "전체 요청",
    f"{total_count:,}건"
)

col2.metric(
    "완료",
    f"{completed_count:,}건"
)

col3.metric(
    "미완료",
    f"{unfinished_count:,}건"
)

col4.metric(
    "긴급 미완료",
    f"{urgent_unfinished_count:,}건"
)

col5.metric(
    "완료율",
    f"{completion_rate:.1f}%"
)


# =========================================================
# 긴급 미완료 알림
# =========================================================
if urgent_unfinished_count > 0:

    st.warning(
        f"⚠️ 긴급도가 '상'이면서 아직 완료되지 않은 요청이 "
        f"{urgent_unfinished_count}건 있습니다."
    )


st.divider()


# =========================================================
# 주별 접수 건수
# =========================================================
st.subheader("📈 주별 접수 현황")


weekly_counts = (
    filtered_df
    .groupby(
        [
            "week_start",
            "week_label"
        ],
        as_index=False
    )
    .size()
    .rename(
        columns={
            "size": "요청건수"
        }
    )
    .sort_values(
        "week_start"
    )
)


fig_week = px.line(
    weekly_counts,
    x="week_label",
    y="요청건수",
    markers=True,
    text="요청건수",
    title="주별 요청 접수 건수"
)


fig_week.update_traces(
    textposition="top center"
)


fig_week.update_layout(
    xaxis_title="주 시작일",
    yaxis_title="요청 건수",
    hovermode="x unified"
)


st.plotly_chart(
    fig_week,
    use_container_width=True
)


# =========================================================
# 업무분류 / 상태 그래프
# =========================================================
chart_col1, chart_col2 = st.columns(2)


# ---------------------------------------------------------
# 업무분류
# ---------------------------------------------------------
with chart_col1:

    st.subheader("🗂 업무분류별 현황")

    category_counts = (
        filtered_df["category"]
        .value_counts()
        .reset_index()
    )

    category_counts.columns = [
        "업무분류",
        "요청건수"
    ]


    fig_category = px.bar(
        category_counts,
        x="업무분류",
        y="요청건수",
        text="요청건수"
    )


    fig_category.update_traces(
        textposition="outside"
    )


    fig_category.update_layout(
        xaxis_title="",
        yaxis_title="요청 건수"
    )


    st.plotly_chart(
        fig_category,
        use_container_width=True
    )


# ---------------------------------------------------------
# 처리상태
# ---------------------------------------------------------
with chart_col2:

    st.subheader("✅ 처리상태별 현황")

    status_counts = (
        filtered_df["status"]
        .value_counts()
        .reset_index()
    )

    status_counts.columns = [
        "처리상태",
        "요청건수"
    ]


    fig_status = px.pie(
        status_counts,
        names="처리상태",
        values="요청건수",
        hole=0.5
    )


    fig_status.update_traces(
        textinfo="label+value+percent"
    )


    st.plotly_chart(
        fig_status,
        use_container_width=True
    )


# =========================================================
# 긴급도 / AI 활용기준
# =========================================================
chart_col3, chart_col4 = st.columns(2)


# ---------------------------------------------------------
# 긴급도
# ---------------------------------------------------------
with chart_col3:

    st.subheader("🚨 긴급도별 현황")

    urgency_counts = (
        filtered_df["urgency"]
        .value_counts()
        .reindex(
            ["상", "보통", "하"]
        )
        .dropna()
        .reset_index()
    )

    urgency_counts.columns = [
        "긴급도",
        "요청건수"
    ]


    fig_urgency = px.bar(
        urgency_counts,
        x="긴급도",
        y="요청건수",
        text="요청건수"
    )


    fig_urgency.update_traces(
        textposition="outside"
    )


    fig_urgency.update_layout(
        xaxis_title="",
        yaxis_title="요청 건수"
    )


    st.plotly_chart(
        fig_urgency,
        use_container_width=True
    )


# ---------------------------------------------------------
# AI 처리기준
# ---------------------------------------------------------
with chart_col4:

    st.subheader("🤖 AI 처리기준 현황")

    ai_counts = (
        filtered_df["ai_handling"]
        .value_counts()
        .reset_index()
    )

    ai_counts.columns = [
        "AI 처리기준",
        "요청건수"
    ]


    fig_ai = px.bar(
        ai_counts,
        x="AI 처리기준",
        y="요청건수",
        text="요청건수"
    )


    fig_ai.update_traces(
        textposition="outside"
    )


    fig_ai.update_layout(
        xaxis_title="",
        yaxis_title="요청 건수"
    )


    st.plotly_chart(
        fig_ai,
        use_container_width=True
    )


# =========================================================
# 업무분류 × 상태
# =========================================================
st.divider()

st.subheader("📊 업무분류별 처리상태")


category_status = (
    filtered_df
    .groupby(
        [
            "category",
            "status"
        ]
    )
    .size()
    .reset_index(
        name="요청건수"
    )
)


fig_category_status = px.bar(
    category_status,
    x="category",
    y="요청건수",
    color="status",
    barmode="stack",
    text="요청건수",
    labels={
        "category": "업무분류",
        "status": "처리상태"
    }
)


fig_category_status.update_layout(
    xaxis_title="",
    yaxis_title="요청 건수"
)


st.plotly_chart(
    fig_category_status,
    use_container_width=True
)


# =========================================================
# 상세 요청 목록
# =========================================================
st.divider()

st.subheader("📋 요청 상세 목록")

st.caption(
    "긴급도가 '상'이고 상태가 '완료'가 아닌 요청은 강조하여 표시합니다."
)


display_df = filtered_df[
    [
        "request_id",
        "request_date",
        "category",
        "summary",
        "urgency",
        "status",
        "ai_handling"
    ]
].copy()


display_df["request_date"] = (
    display_df["request_date"]
    .dt.strftime("%Y-%m-%d")
)


display_df.columns = [
    "요청번호",
    "접수일",
    "업무분류",
    "요청내용",
    "긴급도",
    "처리상태",
    "AI 처리기준"
]


# ---------------------------------------------------------
# 긴급 미완료 행 강조
# ---------------------------------------------------------
def highlight_urgent(row):

    if (
        row["긴급도"] == "상"
        and row["처리상태"] != "완료"
    ):

        return [
            "background-color: #ffe5e5; "
            "font-weight: bold;"
        ] * len(row)

    return [
        ""
    ] * len(row)


styled_df = (
    display_df
    .style
    .apply(
        highlight_urgent,
        axis=1
    )
)


st.dataframe(
    styled_df,
    use_container_width=True,
    hide_index=True
)


# =========================================================
# 데이터 요약
# =========================================================
with st.expander(
    "📑 필터링 데이터 요약 보기"
):

    summary_col1, summary_col2 = st.columns(2)


    with summary_col1:

        st.write("**업무분류별 건수**")

        st.dataframe(
            category_counts,
            use_container_width=True,
            hide_index=True
        )


    with summary_col2:

        st.write("**처리상태별 건수**")

        st.dataframe(
            status_counts,
            use_container_width=True,
            hide_index=True
        )


# =========================================================
# 다운로드
# =========================================================
st.divider()


download_csv = (
    display_df
    .to_csv(
        index=False
    )
    .encode(
        "utf-8-sig"
    )
)


st.download_button(
    "⬇️ 현재 필터 결과 CSV 다운로드",
    data=download_csv,
    file_name="업무지원요청_필터결과.csv",
    mime="text/csv"
)


# =========================================================
# 파일 정보
# =========================================================
st.caption(
    f"업로드 파일: {uploaded_file.name} · "
    f"인코딩: {encoding} · "
    f"전체 데이터: {len(df):,}건"
)
