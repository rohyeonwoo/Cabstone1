# bus.py
from datetime import datetime, timedelta

KST_OFFSET = timedelta(hours=9)

def get_now_kst():
    # 로컬 PC가 이미 한국 시간대라면 그냥 return datetime.now() 로 써도 됨
    return datetime.utcnow() + KST_OFFSET


# =============================
# 1. 기본 데이터 정의
# =============================

A_STOPS = [
    "정문",
    "약학대학",
    "해대1호관",
    "본관",
    "학생회관",
    "인문대 서쪽",
    "학생생활관",
    "인문대 동쪽",
    "중앙도서관",
    "의과대학",
    "공대4호관",
    "교양동",
]

B_STOPS = [
    "정문",
    "약학대학",
    "해대1호관",
    "교양동",
    "공대4호관",
    "의과대학",
    "중앙도서관",
    "인문대 동쪽",
    "학생생활관",
    "인문대 서쪽",
    "학생회관",
    "본관",
]

A_START_TIMES = [
    "08:05","08:25","08:45","09:30","10:05","10:25","10:45","11:20","12:40",
    "13:05","13:25","13:45","14:30","15:05","15:25","15:45","16:30","17:00",
    "17:20","17:40","18:10","18:20","18:40",
]

B_START_TIMES = [
    "08:10","08:30","08:50","09:40","10:10","10:30","10:50","11:30","12:50",
    "13:10","13:30","13:50","14:40","15:10","15:30","15:50","16:40","17:10",
    "17:30","17:50","18:10","18:30","18:50",
]

TRAVEL_MIN_PER_STOP = 1


# =============================
# 2. 유틸 함수
# =============================

def _parse_time_to_today(time_str: str) -> datetime:
    """'HH:MM' 형태를 오늘 날짜의 datetime 객체로 변환."""
    now = get_now_kst()
    hour, minute = map(int, time_str.split(":"))
    return now.replace(hour=hour, minute=minute, second=0, microsecond=0)


def build_full_timetable(start_times, stops):
    """
    시작 정류장 출발 시각과 정류장 리스트를 바탕으로
    전체 정류장 시간표(각 회차별 dict)를 만들어 반환.
    """
    table = []
    for idx, start_str in enumerate(start_times, start=1):
        start_dt = _parse_time_to_today(start_str)
        row = {"회차": idx}
        for offset, stop in enumerate(stops):
            depart_time = (start_dt + timedelta(
                minutes=TRAVEL_MIN_PER_STOP * offset
            )).strftime("%H:%M")
            row[stop] = depart_time
        table.append(row)
    return table


def minutes_until_next_departure(start_times, now=None):
    """
    시작 정류장에서 다음 버스까지 남은 분(minute)을 계산.
    start_times: 'HH:MM' 문자열 리스트 (오름차순 가정)
    now: datetime 객체 (생략 시 현재 시각 사용)
    반환: (남은 분, 다음 출발 시각 문자열) 또는 (None, None) – 오늘 운행 종료
    """
    if now is None:
        now = get_now_kst()
    today = now.date()

    departures = []
    for t in start_times:
        hour, minute = map(int, t.split(":"))
        departures.append(
            datetime(
                year=today.year,
                month=today.month,
                day=today.day,
                hour=hour,
                minute=minute,
            )
        )

    for depart in departures:
        if depart >= now:
            diff_min = int((depart - now).total_seconds() // 60)
            return diff_min, depart.strftime("%H:%M")

    return None, None


def _format_table(headers, rows) -> str:
    """문자열로 표를 만들어 주는 함수."""
    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(cell)))

    def fmt_row(row_vals):
        return " | ".join(
            str(v).ljust(col_widths[i]) for i, v in enumerate(row_vals)
        )

    lines = [fmt_row(headers)]
    lines.append("-" * (sum(col_widths) + 3 * (len(headers) - 1)))
    for r in rows:
        lines.append(fmt_row(r))
    return "\n".join(lines)


# =============================
# 3. 외부에서 호출할 수 있는 순수 반환 함수들
# =============================

def get_minutes_until_next_A() -> str:
    """A코스 정문 출발 기준 남은 시간 텍스트 리턴."""
    now = get_now_kst()
    mins, next_time = minutes_until_next_departure(A_START_TIMES, now)
    if mins is None:
        return "오늘 A코스 버스(정문 출발)의 운행이 모두 종료되었습니다."
    elif mins == 0:
        return f"A코스 버스가 지금 바로 출발합니다! (정문 출발 시각: {next_time})"
    else:
        return (
            f"A코스 버스 정문 출발 기준으로 다음 차까지 {mins}분 남았습니다. "
            f"(다음 출발 시각: {next_time})"
        )


def get_minutes_until_next_B() -> str:
    """B코스 정문 출발 기준 남은 시간 텍스트 리턴."""
    now = get_now_kst()
    mins, next_time = minutes_until_next_departure(B_START_TIMES, now)
    if mins is None:
        return "오늘 B코스 버스(정문 출발)의 운행이 모두 종료되었습니다."
    elif mins == 0:
        return f"B코스 버스가 지금 바로 출발합니다! (정문 출발 시각: {next_time})"
    else:
        return (
            f"B코스 버스 정문 출발 기준으로 다음 차까지 {mins}분 남았습니다. "
            f"(다음 출발 시각: {next_time})"
        )


def get_A_timetable_text() -> str:
    """A코스 전체 시간표를 문자열로 리턴."""
    full = build_full_timetable(A_START_TIMES, A_STOPS)

    headers1 = ["회차", "정문", "약학대학", "해대1호관", "본관", "학생회관", "인문대 서쪽"]
    rows1 = []
    for row in full:
        rows1.append(
            [
                row["회차"],
                row["정문"],
                row["약학대학"],
                row["해대1호관"],
                row["본관"],
                row["학생회관"],
                row["인문대 서쪽"],
            ]
        )
    part1 = "===== A코스 (정문 → 인문대 서쪽 방향) =====\n" + _format_table(headers1, rows1)

    headers2 = ["회차", "학생생활관", "인문대 동쪽", "중앙도서관", "의과대학", "공대4호관", "교양동"]
    rows2 = []
    for row in full:
        rows2.append(
            [
                row["회차"],
                row["학생생활관"],
                row["인문대 동쪽"],
                row["중앙도서관"],
                row["의과대학"],
                row["공대4호관"],
                row["교양동"],
            ]
        )
    part2 = "===== A코스 (학생생활관 → 교양동 방향) =====\n" + _format_table(headers2, rows2)

    return part1 + "\n\n" + part2


def get_B_timetable_text() -> str:
    """B코스 전체 시간표를 문자열로 리턴."""
    full = build_full_timetable(B_START_TIMES, B_STOPS)

    headers1 = ["회차", "정문", "약학대학", "해대1호관", "교양동", "공대4호관", "의과대학"]
    rows1 = []
    for row in full:
        rows1.append(
            [
                row["회차"],
                row["정문"],
                row["약학대학"],
                row["해대1호관"],
                row["교양동"],
                row["공대4호관"],
                row["의과대학"],
            ]
        )
    part1 = "===== B코스 (정문 → 의과대학 방향) =====\n" + _format_table(headers1, rows1)

    headers2 = ["회차", "중앙도서관", "인문대 동쪽", "학생생활관", "인문대 서쪽", "학생회관", "본관"]
    rows2 = []
    for row in full:
        rows2.append(
            [
                row["회차"],
                row["중앙도서관"],
                row["인문대 동쪽"],
                row["학생생활관"],
                row["인문대 서쪽"],
                row["학생회관"],
                row["본관"],
            ]
        )
    part2 = "===== B코스 (중앙도서관 → 본관 방향) =====\n" + _format_table(headers2, rows2)

    return part1 + "\n\n" + part2

# =============================
# 4. MCP entrypoint (pipeline.py에서 호출)
# =============================

def run_bus_tool(question: str) -> str:
    """
    MCP용 버스 도구 엔트리 포인트.
    사용자의 질문 내용을 분석하여 적절한 버스 기능을 실행해 결과를 리턴한다.
    """

    q = question.lower()

    # 1) A코스 시간표 요청
    if "a코스" in q and "시간표" in q:
        return get_A_timetable_text()

    # 2) B코스 시간표 요청
    if "b코스" in q and "시간표" in q:
        return get_B_timetable_text()

    # 3) 다음 A 버스
    if "a코스" in q and ("몇 분" in q or "다음" in q or "출발" in q):
        return get_minutes_until_next_A()

    # 4) 다음 B 버스
    if "b코스" in q and ("몇 분" in q or "다음" in q or "출발" in q):
        return get_minutes_until_next_B()

    # 5) A/B 언급 없고 “버스 언제 와” 유형
    if "버스" in q and ("몇 분" in q or "언제" in q or "다음" in q):
        # 기본은 A코스 우선 제공
        return get_minutes_until_next_A()

    # 6) 아무 매칭도 안 되면 기본 안내
    return "버스 정보를 이해하지 못했습니다. 'A코스 시간표', 'B코스 몇 분', 'A코스 다음 버스'처럼 질문해주세요."