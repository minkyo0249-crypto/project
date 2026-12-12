"""
기상청 기준 계절 구분 (일평균기온 9일 이동평균)
- 봄  : 5℃ 이상으로 올라간 뒤 다시 내려가지 않는 첫날
- 여름: 20℃ 이상으로 올라간 뒤 다시 내려가지 않는 첫날
- 가을: 20℃ 미만으로 내려간 뒤 다시 올라가지 않는 첫날
- 겨울: 5℃ 미만으로 내려간 뒤 다시 올라가지 않는 첫날

핵심 아이디어: "다시 내려가지 않는 첫날" = "기준 미만인 마지막 날의 다음 날".
단, 어디까지 보느냐(탐색 구간)를 정해야 함 →
  올라가는 계절(봄·여름)은 [겨울 최저점 ~ 여름 최고점] 구간에서,
  내려가는 계절(가을·겨울)은 [여름 최고점 ~ 다음 겨울 최저점] 구간에서 찾는다.
"""
import math

import pandas as pd


def load_asos(path):
    """ASOS 일자료 CSV 읽기 — 포털 원본(cp949, 한글 컬럼)과 합친 파일(utf-8) 둘 다 가능"""
    try:
        df = pd.read_csv(path, encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(path, encoding="cp949")
    df = df.rename(columns={"지점": "stn", "지점명": "name",
                            "일시": "date", "평균기온(°C)": "tavg"})
    df["date"] = pd.to_datetime(df["date"])
    return df[["stn", "name", "date", "tavg"]]


def add_ma9(df):
    """지점별 9일 중심 이동평균"""
    out = []
    for (stn, name), g in df.groupby(["stn", "name"]):
        # 빠진 날짜를 채우고(행 개수가 아니라 실제 날짜 기준으로 9일 평균을 내기 위해),
        # 3일 이하 결측은 앞뒤 값으로 선형 보간
        g = g.set_index("date").sort_index()
        full = pd.date_range(g.index.min(), g.index.max(), freq="D")
        g = g.reindex(full)
        g["stn"], g["name"] = stn, name
        g["tavg"] = g["tavg"].interpolate(limit=3, limit_area="inside")
        g["ma9"] = g["tavg"].rolling(9, center=True, min_periods=9).mean()
        out.append(g.rename_axis("date").reset_index())
    return pd.concat(out, ignore_index=True)


def _start_after_last(seg, cond):
    """구간 seg에서 cond를 만족하는 마지막 날의 '다음 날' 반환"""
    hit = seg[cond(seg["ma9"])]
    if hit.empty:          # 구간 내내 기준을 이미 넘음 → 구간 첫날
        return seg["date"].iloc[0]
    idx = seg.index.get_loc(hit.index[-1])
    if idx + 1 >= len(seg):  # 끝까지 기준 미달 → 그 계절 없음
        return None
    return seg["date"].iloc[idx + 1]


def season_for_year(s, year):
    """
    s: 한 지점의 DataFrame (date, ma9), 날짜순
    year: 대상 연도
    반환: 각 계절 시작일과 길이(일)
    """
    s = s.set_index("date", drop=False)

    def window(a, b):
        return s.loc[a:b].reset_index(drop=True)

    # 겨울 최저점(1~2월), 여름 최고점(7~8월), 다음 겨울 최저점(다음해 1~2월)
    jan = window(f"{year}-01-01", f"{year}-02-28")
    summ = window(f"{year}-07-01", f"{year}-08-31")
    nxt = window(f"{year+1}-01-01", f"{year+1}-02-28")
    if jan["ma9"].isna().all() or summ["ma9"].isna().all():
        return None
    # 다음 해 1~2월 자료가 없으면(올해처럼 진행 중인 해) 겨울은 판정 보류
    partial = nxt["ma9"].isna().all()
    t_min = jan.loc[jan["ma9"].idxmin(), "date"]
    t_max = summ.loc[summ["ma9"].idxmax(), "date"]
    t_min2 = s["date"][s["ma9"].notna()].iloc[-1] if partial else nxt.loc[nxt["ma9"].idxmin(), "date"]

    up = window(t_min, t_max)      # 기온 상승기
    down = window(t_max, t_min2)   # 기온 하강기

    spring = _start_after_last(up, lambda x: x < 5)
    summer = _start_after_last(up, lambda x: x < 20)
    autumn = _start_after_last(down, lambda x: x >= 20)
    winter = None if partial else _start_after_last(down, lambda x: x >= 5)
    # 기상청 겨울 세부조건: 5℃ 미만이 10일 이상 지속되어야 함
    if winter is not None:
        nxt10 = s.loc[winter:winter + pd.Timedelta(days=9), "ma9"]
        if len(nxt10) < 10 or (nxt10 >= 5).any():
            winter = None

    # 다음 해 봄 시작일 (겨울 길이 계산용)
    nxt_up = window(t_min2, f"{year+1}-08-31") if not partial else pd.DataFrame()
    next_spring = _start_after_last(nxt_up, lambda x: x < 5) if not nxt_up.empty else None

    def days(a, b):
        return (b - a).days if a is not None and b is not None else None

    return {
        "year": year,
        "spring_start": spring, "summer_start": summer,
        "autumn_start": autumn, "winter_start": winter,
        "spring_days": days(spring, summer),
        "summer_days": days(summer, autumn),
        "autumn_days": days(autumn, winter if winter is not None else next_spring),
        "winter_days": days(winter, next_spring),
    }


def season_table(df):
    """모든 지점 × 연도별 계절 시작일과 길이 표"""
    df = add_ma9(df)
    rows = []
    for (stn, name), s in df.groupby(["stn", "name"]):
        s = s.sort_values("date")
        for y in range(s["date"].dt.year.min(), s["date"].dt.year.max() + 1):
            r = season_for_year(s, y)
            if r:
                rows.append({"stn": stn, "name": name, **r,
                             "data_end": s["date"][s["ma9"].notna()].iloc[-1]})
    return pd.DataFrame(rows)


def get_season(table, name, date):
    """
    날짜 하나 → 그날의 계절
    table: season_table() 결과, name: 지점명(예: "서울"), date: "2023-09-20" 등
    반환: {"season": "여름", "start": 시작일, "day": 시작 n일째} 또는 판정 불가 시 None
    """
    date = pd.Timestamp(date)
    t = table[table["name"] == name]
    events = []  # (시작일, 계절) 목록을 시간순으로
    for _, r in t.iterrows():
        for col, label in [("spring_start", "봄"), ("summer_start", "여름"),
                           ("autumn_start", "가을"), ("winter_start", "겨울")]:
            if pd.notna(r[col]):
                events.append((pd.Timestamp(r[col]), label))
    events.sort()
    past = [e for e in events if e[0] <= date]
    future = [e for e in events if e[0] > date]
    if not past:                 # 데이터 범위 밖
        return None
    start, label = past[-1]
    res = {"season": label, "start": start.date(), "day": (date - start).days + 1,
           "provisional": False}
    if not future:
        # 다음 계절 시작이 아직 안 잡힘 → 자료 끝 이후 날짜는 판정 불가,
        # 자료 안쪽이면 '잠정' (예: 올해 가을 이후 → 겨울 시작 여부는 1~2월 자료가 쌓여야 확정)
        if date > t["data_end"].max():
            return None
        res["provisional"] = True
    return res



# ───────── 24절기 (입춘·입하·입추·입동) ─────────
# 절기는 태양 황경으로 정해짐: 입춘 315°, 입하 45°, 입추 135°, 입동 225°

def _sun_longitude(jd):
    """태양의 겉보기 황경(도), 저정밀 공식(Meeus) — 오차 약 0.01°"""
    T = (jd - 2451545.0) / 36525
    L0 = 280.46646 + 36000.76983 * T
    M = math.radians(357.52911 + 35999.05029 * T)
    C = ((1.914602 - 0.004817 * T) * math.sin(M) + 0.019993 * math.sin(2 * M)
         + 0.000289 * math.sin(3 * M))
    omega = math.radians(125.04 - 1934.136 * T)
    return (L0 + C - 0.00569 - 0.00478 * math.sin(omega)) % 360


def _jd(ts):
    return ts.to_julian_date()


def jeolgi_date(year, target):
    """해당 연도에 태양 황경이 target(도)을 지나는 날짜(한국시간)"""
    day = pd.Timestamp(f"{year}-01-01") - pd.Timedelta(hours=9)  # KST 자정 = UTC 전날 15시
    for i in range(366):
        a = _sun_longitude(_jd(day + pd.Timedelta(days=i)))
        b = _sun_longitude(_jd(day + pd.Timedelta(days=i + 1)))
        if (a - target) % 360 > 180 and (b - target) % 360 < 180:
            return (pd.Timestamp(f"{year}-01-01") + pd.Timedelta(days=i)).date()
    return None


def jeolgi_season(date):
    """날짜 → 절기상 계절과 그 기준 절기"""
    date = pd.Timestamp(date)
    y = date.year
    marks = [(jeolgi_date(y, 315), "봄", "입춘"), (jeolgi_date(y, 45), "여름", "입하"),
             (jeolgi_date(y, 135), "가을", "입추"), (jeolgi_date(y, 225), "겨울", "입동")]
    cur = ("겨울", "입동", jeolgi_date(y - 1, 225))  # 입춘 전이면 전년도 입동부터 겨울
    for d, season, name in marks:
        if date.date() >= d:
            cur = (season, name, d)
    return {"season": cur[0], "jeolgi": cur[1], "jeolgi_date": cur[2]}


def _josa(word, a, b):
    """받침 있으면 a, 없으면 b (예: 서울은 / 부산은 / 대구는)"""
    code = ord(word[-1]) - 0xAC00
    return a if 0 <= code < 11172 and code % 28 else b


def compare(table, name, date):
    """앱에서 바로 쓰는 결과 문장"""
    real = get_season(table, name, date)
    if real is None:
        return "이 날짜는 아직 판정할 수 없거나 자료 범위 밖이에요."
    jg = jeolgi_season(date)
    d = pd.Timestamp(date)
    head = f"{d.year}년 {d.month}월 {d.day}일, {name}{_josa(name, '은', '는')} {real['season']}이었어요 ({real['season']} 시작 {real['day']}일째)."
    if real["provisional"]:
        head += " (다음 계절이 아직 안 정해져서 잠정 판정이에요)"
    if real["season"] == jg["season"]:
        tail = f" 절기로도 {jg['season']}이에요!"
    else:
        tail = (f" 절기로는 {jg['jeolgi']}({jg['jeolgi_date'].month}월 {jg['jeolgi_date'].day}일)"
                f"{_josa(jg['jeolgi'], '이', '가')} 지나 "
                f"{jg['season']}이지만, 실제로는 {real['season']}이었어요!")
        if real["season"] == "가을" and d.month in (1, 2, 3):
            tail += f" 이 해 {name}에는 기후학적 겨울이 없었어요."
    return head + tail


if __name__ == "__main__":
    import sys
    df = load_asos(sys.argv[1])          # 예: python season.py asos_daily.csv
    out = season_table(df)
    out.to_csv("seasons.csv", index=False, encoding="utf-8-sig")
    print(out.tail(10))
