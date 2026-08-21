import streamlit as st
import pandas as pd
import requests
import datetime
import uuid
import json
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(
    page_title="팀 예산 관리 시스템",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

APPS_SCRIPT_CODE = """
function doGet(e) {
  var sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName("예산내역");
  if (!sheet) return ContentService.createTextOutput(JSON.stringify({"error": "Sheet not found"})).setMimeType(ContentService.MimeType.JSON);
  
  var data = sheet.getDataRange().getValues();
  if (data.length <= 1) return ContentService.createTextOutput(JSON.stringify([])).setMimeType(ContentService.MimeType.JSON);
  
  var headers = data[0];
  var result = [];
  for (var i = 1; i < data.length; i++) {
    var row = data[i];
    var obj = {};
    for (var j = 0; j < headers.length; j++) {
      obj[headers[j]] = row[j];
    }
    result.push(obj);
  }
  return ContentService.createTextOutput(JSON.stringify(result)).setMimeType(ContentService.MimeType.JSON);
}

function doPost(e) {
  var sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName("예산내역");
  
  // CORS 및 프리플라이트 요청 처리 (필요시)
  if (typeof e.postData === 'undefined') {
    return ContentService.createTextOutput(JSON.stringify({"status": "error", "message": "No post data"})).setMimeType(ContentService.MimeType.JSON);
  }

  var request = JSON.parse(e.postData.contents);
  var action = request.action;
  
  if (action === "add") {
    var item = request.data;
    sheet.appendRow([item.id, item.month, item.member, item.category, item.amount]);
    return ContentService.createTextOutput(JSON.stringify({"status": "success", "action": "add"})).setMimeType(ContentService.MimeType.JSON);
  } 
  else if (action === "delete") {
    var idToDelete = String(request.id);
    var data = sheet.getDataRange().getValues();
    for (var i = 1; i < data.length; i++) {
      if (String(data[i][0]) === idToDelete) {
        sheet.deleteRow(i + 1);
        return ContentService.createTextOutput(JSON.stringify({"status": "success", "action": "delete"})).setMimeType(ContentService.MimeType.JSON);
      }
    }
    return ContentService.createTextOutput(JSON.stringify({"error": "ID not found"})).setMimeType(ContentService.MimeType.JSON);
  }
  else if (action === "clear") {
    var lastRow = sheet.getLastRow();
    if (lastRow > 1) {
        sheet.getRange(2, 1, lastRow - 1, sheet.getLastColumn()).clearContent();
    }
    return ContentService.createTextOutput(JSON.stringify({"status": "success", "action": "clear"})).setMimeType(ContentService.MimeType.JSON);
  }
}
"""

def fetch_data(api_url):
    """Google Apps Script 웹 앱에서 데이터를 가져옵니다."""
    if not api_url:
        return pd.DataFrame()
    try:
        response = requests.get(api_url, timeout=10)
        response.raise_for_status()
        data = response.json()
        if not data or "error" in data:
            return pd.DataFrame()
        return pd.DataFrame(data)
    except Exception as e:
        st.sidebar.error(f"데이터 로드 실패: {e}")
        return pd.DataFrame()

def add_entry(api_url, entry_data):
    """새로운 예산 내역을 Google Sheet에 추가합니다."""
    payload = {
        "action": "add",
        "data": entry_data
    }
    try:
        response = requests.post(api_url, json=payload, timeout=10)
        return response.json().get("status") == "success"
    except Exception as e:
        st.error(f"데이터 저장 실패: {e}")
        return False

def delete_entry(api_url, entry_id):
    """특정 ID의 예산 내역을 삭제합니다."""
    payload = {
        "action": "delete",
        "id": entry_id
    }
    try:
        response = requests.post(api_url, json=payload, timeout=10)
        return response.json().get("status") == "success"
    except Exception as e:
        st.error(f"데이터 삭제 실패: {e}")
        return False

def clear_all_data(api_url):
    """모든 데이터를 초기화합니다."""
    payload = {"action": "clear"}
    try:
        response = requests.post(api_url, json=payload, timeout=15)
        return response.json().get("status") == "success"
    except Exception as e:
        st.error(f"초기화 실패: {e}")
        return False

if "api_url" not in st.session_state:
    st.session_state.api_url = ""
if "refresh_trigger" not in st.session_state:
    st.session_state.refresh_trigger = 0

with st.sidebar:
    st.title("⚙️ 설정")
    st.write("Google Apps Script 웹 앱 URL을 입력하세요.")
    api_url_input = st.text_input("Web App URL", type="password", value=st.session_state.api_url)
    
    if api_url_input != st.session_state.api_url:
        st.session_state.api_url = api_url_input
        st.rerun()

    if st.session_state.api_url:
        st.success("URL이 입력되었습니다.")
        if st.button("🔄 데이터 수동 새로고침"):
            st.session_state.refresh_trigger += 1
            st.rerun()
            
    st.markdown("---")
    st.caption("개발: Streamlit & Google Sheets 연동")

df = pd.DataFrame()
if st.session_state.api_url:
    with st.spinner("구글 시트에서 데이터를 불러오는 중..."):
        df = fetch_data(st.session_state.api_url)
        # amount 컬럼 숫자형 변환
        if not df.empty and 'amount' in df.columns:
            df['amount'] = pd.to_numeric(df['amount'], errors='coerce').fillna(0)

st.title("📊 팀 예산 관리 시스템")
st.markdown("부장님 보고용 월별 예산 취합 및 대시보드 (DB: Google Sheets)")

tab_input, tab_dashboard, tab_guide = st.tabs(["📝 데이터 입력 및 관리", "📈 전체 대시보드", "🛠️ 구글 시트 연동 가이드"])

with tab_input:
    if not st.session_state.api_url:
        st.warning("왼쪽 사이드바(⚙️ 설정)에 Google Apps Script URL을 먼저 입력해주세요! 연동 방법은 '🛠️ 구글 시트 연동 가이드' 탭을 확인하세요.")
    else:
        col1, col2 = st.columns([1, 2])
        
        # Input Form
        with col1:
            st.subheader("내역 입력")
            with st.form("budget_form", clear_on_submit=True):
                member = st.selectbox("팀원 선택", ["부장님", "팀원1", "팀원2", "팀원3", "팀원4"])
                
                # Default to current month
                today = datetime.date.today()
                month_input = st.date_input("해당 월 (날짜 선택시 해당 월로 기록됨)", value=today)
                month_str = month_input.strftime("%Y-%m")
                
                category = st.selectbox("예산 항목", ["수선유지비", "비품", "개량공사"])
                amount = st.number_input("사용 금액 (원)", min_value=0, step=1000)
                
                submitted = st.form_submit_button("기록 저장하기", use_container_width=True)
                
                if submitted:
                    if amount <= 0:
                        st.error("금액은 0원보다 커야 합니다.")
                    else:
                        entry_id = str(uuid.uuid4())
                        new_data = {
                            "id": entry_id,
                            "month": month_str,
                            "member": member,
                            "category": category,
                            "amount": int(amount)
                        }
                        with st.spinner("구글 시트에 저장 중..."):
                            if add_entry(st.session_state.api_url, new_data):
                                st.success("성공적으로 기록되었습니다!")
                                st.session_state.refresh_trigger += 1
                                st.rerun()
                                
        # History Table & Deletion
        with col2:
            st.subheader("📂 최근 입력 내역")
            
            if df.empty:
                st.info("등록된 데이터가 없습니다.")
            else:
                # 역순(최근) 정렬하여 표시
                display_df = df.iloc[::-1].reset_index(drop=True)
                
                # 보여주기용 데이터프레임 포맷팅
                view_df = display_df[['month', 'member', 'category', 'amount']].copy()
                view_df.columns = ['연월', '팀원', '항목', '금액(원)']
                st.dataframe(view_df, use_container_width=True, height=250)
                
                st.markdown("---")
                st.subheader("🗑️ 내역 삭제")
                
                # 삭제용 selectbox를 위해 항목 라벨 만들기
                delete_options = {}
                for _, row in display_df.iterrows():
                    label = f"[{row['month']}] {row['member']} - {row['category']} : {row['amount']:,}원"
                    delete_options[label] = row['id']
                
                col_del_1, col_del_2 = st.columns([3, 1])
                with col_del_1:
                    selected_del_label = st.selectbox("삭제할 내역 선택", options=list(delete_options.keys()))
                with col_del_2:
                    st.write("") # 간격 맞추기
                    st.write("")
                    if st.button("선택 삭제", type="primary"):
                        target_id = delete_options[selected_del_label]
                        with st.spinner("구글 시트에서 삭제 중..."):
                            if delete_entry(st.session_state.api_url, target_id):
                                st.success("삭제 완료!")
                                st.session_state.refresh_trigger += 1
                                st.rerun()
                                
                if st.button("모든 데이터 초기화 (전체 삭제)", type="primary", key="clear_all"):
                    with st.spinner("모든 데이터를 지우는 중..."):
                        if clear_all_data(st.session_state.api_url):
                            st.success("초기화 완료!")
                            st.session_state.refresh_trigger += 1
                            st.rerun()

with tab_dashboard:
    if df.empty:
        st.warning("데이터가 없어 대시보드를 표시할 수 없습니다.")
    else:
        # Metrics Calculation
        total_amount = df['amount'].sum()
        total_count = len(df)
        
        current_month = datetime.date.today().strftime("%Y-%m")
        this_month_df = df[df['month'] == current_month]
        
        if not this_month_df.empty:
            top_category_series = this_month_df.groupby('category')['amount'].sum()
            top_category_name = top_category_series.idxmax()
            top_category_val = top_category_series.max()
            top_cat_text = f"{top_category_name} ({top_category_val:,.0f}원)"
        else:
            top_cat_text = "-"

        # Top KPI Metrics
        m1, m2, m3 = st.columns(3)
        m1.metric("전체 누적 사용액", f"{total_amount:,.0f}원")
        m2.metric(f"이번 달({current_month}) 최대 사용 항목", top_cat_text)
        m3.metric("총 데이터 건수", f"{total_count}건")
        
        st.markdown("<br>", unsafe_allow_html=True)
        
        # Charts Container
        chart_col1, chart_col2 = st.columns(2)
        
        with chart_col1:
            st.markdown("### 🏠 항목별 예산 분포")
            cat_sum = df.groupby('category')['amount'].sum().reset_index()
            fig_pie = px.pie(
                cat_sum, 
                names='category', 
                values='amount', 
                hole=0.4,
                color='category',
                color_discrete_map={
                    '수선유지비': '#3b82f6', 
                    '비품': '#10b981', 
                    '개량공사': '#8b5cf6'
                }
            )
            fig_pie.update_layout(margin=dict(t=30, b=0, l=0, r=0))
            st.plotly_chart(fig_pie, use_container_width=True)
            
        with chart_col2:
            st.markdown("### 👥 팀원별 누적 사용액")
            mem_sum = df.groupby('member')['amount'].sum().reset_index()
            fig_bar = px.bar(
                mem_sum, 
                x='member', 
                y='amount', 
                text_auto='.2s',
                color_discrete_sequence=['#60a5fa']
            )
            fig_bar.update_layout(
                margin=dict(t=30, b=0, l=0, r=0),
                xaxis_title="", 
                yaxis_title="금액(원)"
            )
            st.plotly_chart(fig_bar, use_container_width=True)
            
        st.markdown("---")
        
        # Summary Table (Pivot)
        st.markdown("### 📅 월별/항목별 요약 테이블 (취합본)")
        pivot_df = df.pivot_table(
            index='month', 
            columns='category', 
            values='amount', 
            aggfunc='sum', 
            fill_value=0
        )
        
        # 필요한 항목들이 피벗에 없을 경우 0으로 채우기 위해 Reindex
        categories = ["수선유지비", "비품", "개량공사"]
        for cat in categories:
            if cat not in pivot_df.columns:
                pivot_df[cat] = 0
                
        pivot_df = pivot_df[categories]
        pivot_df['합계'] = pivot_df.sum(axis=1)
        pivot_df = pivot_df.sort_index(ascending=False) # 최근 달이 위로
        
        # Streamlit table formatting
        st.dataframe(
            pivot_df.style.format("{:,.0f}").background_gradient(cmap='Blues', subset=['합계']), 
            use_container_width=True
        )

with tab_guide:
    st.header("🛠️ Google Sheets & Apps Script 연동 가이드")
    st.markdown("""
    이 앱은 별도의 DB나 서버 인증 없이 당신의 **Google Spreadsheet**를 데이터베이스로 사용합니다.
    아래 순서대로 따라하여 `Web App URL`을 발급받고 왼쪽 사이드바에 입력하세요.
    """)
    
    st.info("**1단계: 스프레드시트 준비하기**")
    st.markdown("""
    1. 구글 드라이브에서 새 **Google 스프레드시트**를 만듭니다.
    2. 시트 탭의 이름을 **`예산내역`** 으로 변경합니다. (띄어쓰기 없이 정확히 입력)
    3. 첫 번째 행(A1 ~ E1)에 차례대로 **`id`, `month`, `member`, `category`, `amount`** 라고 입력합니다. (소문자 유지)
    """)
    
    st.info("**2단계: 앱스 스크립트(Apps Script) 코드 입력**")
    st.markdown("""
    1. 스프레드시트 상단 메뉴에서 **[확장 프로그램] -> [Apps Script]**를 클릭합니다.
    2. 열린 편집기 창의 기본 코드를 모두 지우고, 아래의 코드를 **복사하여 붙여넣습니다.**
    """)
    
    st.code(APPS_SCRIPT_CODE, language="javascript")
    
    st.info("**3단계: 웹 앱(Web App)으로 배포하여 URL 얻기**")
    st.markdown("""
    1. Apps Script 편집기 우측 상단의 파란색 **[배포]** 버튼을 클릭하고 **[새 배포]**를 선택합니다.
    2. 톱니바퀴(유형 선택) 아이콘을 클릭하여 **'웹 앱'**을 체크합니다.
    3. 설정값 지정:
       - 설명: `예산 API` (임의 입력)
       - 실행 주체: **나(본인 계정)**
       - 액세스할 수 있는 사용자: **모든 사용자 (중요!)**
    4. **[배포]** 버튼을 누릅니다. (최초 실행 시 '권한 검토'가 뜨면 고급->안전하지 않음으로 이동하여 허용해줍니다.)
    5. 생성된 **'웹 앱 URL' (https://script.google.com/.../exec)** 을 복사합니다.
    6. Streamlit 앱 화면 **왼쪽 사이드바의 설정 칸**에 해당 URL을 붙여넣기 하시면 연동이 완료됩니다! 🎉
    """)
