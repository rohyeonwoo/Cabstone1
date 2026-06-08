import requests
from bs4 import BeautifulSoup
from datetime import datetime
import re
import urllib3

# SSL 경고 무시
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 백록관(제1학생회관) 메뉴 URL
MENU_URL1 = "https://cms.jejunu.ac.kr/camp/stud/foodmenu/firstfixmenu.htm"

def clean_text(text):
    """지저분한 공백 정리"""
    return re.sub(r'\s+', ' ', text).strip()

def get_today_menu() -> str:
    try:
        now = datetime.now()
        # 매칭할 날짜 패턴들
        # 사이트가 "12.04(목)" 처럼 표기할 확률이 높음
        today_date_str = now.strftime("%m.%d")   # 12.04
        today_date_slash = now.strftime("%m/%d") # 12/04
        
        # 요일 (0:월 ~ 6:일)
        days_kor = ["월", "화", "수", "목", "금", "토", "일"]
        today_char = days_kor[now.weekday()]
        
        print(f"DEBUG: 찾는 날짜='{today_date_str}' 또는 요일='{today_char}'")

        # HTML 요청
        headers = {
            "User-Agent": "Mozilla/5.0"
        }
        res = requests.get(MENU_URL1, headers=headers, verify=False, timeout=5)
        res.encoding = 'utf-8'
        
        soup = BeautifulSoup(res.text, 'html.parser')
        table = soup.find('table')
        
        if not table:
            return "❌ 식단표 테이블을 찾을 수 없습니다."

        # 헤더(컬럼명) 가져오기 -> ['요일', '중식1', '중식2'] 예상
        col_names = []
        thead = table.find('thead')
        if thead:
            headers = thead.find_all(['th', 'td'])
            col_names = [clean_text(h.get_text()) for h in headers]
        else:
            # thead 없으면 첫 번째 tr 사용
            first_row = table.find('tr')
            if first_row:
                col_names = [clean_text(h.get_text()) for h in first_row.find_all(['th', 'td'])]
        
        print(f"DEBUG: 컬럼 이름 -> {col_names}")

        # 본문(tbody) 스캔
        tbody = table.find('tbody')
        rows = tbody.find_all('tr') if tbody else table.find_all('tr')

        found_menu = []
        
        for row in rows:
            cols = row.find_all(['td', 'th'])
            if not cols: continue
            
            # 첫 번째 칸(날짜/요일) 텍스트 가져오기
            date_cell_text = clean_text(cols[0].get_text())
            
            # 헤더 행이면 스킵 (내용이 '요일' 이거나 '구분' 등)
            if "요일" in date_cell_text or "구분" in date_cell_text:
                continue

            # **핵심: 오늘 날짜나 요일이 포함된 행 찾기**
            # 예: "12.04(목)" 안에 "12.04" 혹은 "목"이 있는지 확인
            is_today = False
            if today_date_str in date_cell_text: is_today = True
            elif today_date_slash in date_cell_text: is_today = True
            elif f"({today_char})" in date_cell_text: is_today = True # (목) 형태 확인
            elif date_cell_text == today_char: is_today = True       # 딱 "목" 만 있는 경우
            
            if is_today:
                print(f"DEBUG: 오늘 행 발견! -> {date_cell_text}")
                
                # 해당 행의 나머지 컬럼(메뉴들) 가져오기
                # col_names[1] -> cols[1] (중식1)
                # col_names[2] -> cols[2] (중식2) ...
                
                for i in range(1, len(cols)):
                    menu_name = "메뉴"
                    # 컬럼 이름이 있으면 가져다 쓰기 (예: 중식1, 중식2)
                    if i < len(col_names):
                        menu_name = col_names[i]
                    
                    raw_text = cols[i].get_text(separator=" ", strip=True)
                    menu_desc = clean_text(raw_text)
                    if menu_desc and menu_desc != "-":
                        found_menu.append(f"[{menu_name}]\n{menu_desc}")
                
                # 오늘 행을 찾았으니 루프 종료
                break
        
        if not found_menu:
            return f"❌ 오늘({today_date_str} {today_char}요일) 식단 정보를 찾을 수 없습니다. (휴무일 수 있음)"

        # 결과 조립
        result_title = f"🍱 {today_date_str}({today_char}) 오늘의 학식"
        return result_title + "\n\n" + "\n\n".join(found_menu)

    except Exception as e:
        return f"오류 발생: {str(e)}"
    
# =========================================
# 4. MCP Entrypoint — pipeline.py에서 호출됨
# =========================================

def run_food_tool(question: str) -> str:
    """
    학식(식단) 관련 질문을 받으면 오늘의 메뉴를 반환하는 MCP 용 래퍼.
    pipeline.py에서 import하여 사용함.
    """
    q = question.lower()

    # 학식/식단/메뉴 등의 키워드 확인
    if ("학식" in q) or ("식단" in q) or ("메뉴" in q) or ("밥" in q):
        return get_today_menu()

    # 키워드 없으면 기본 응답
    return "학식 관련 질문이 아닌 것으로 판단되어 메뉴를 찾지 못했습니다. '오늘 학식 뭐야?'처럼 물어보세요."


if __name__ == "__main__":
    print(get_today_menu())