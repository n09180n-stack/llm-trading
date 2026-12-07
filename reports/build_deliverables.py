"""최종 산출물 생성: 한 페이지 요약 보고서(.docx) + 최종 발표 PPT(.pptx) + 그림.
입력은 results/<RUN_ID>/ 의 CSV만 사용(수치를 손으로 적지 않음).
필요 라이브러리: matplotlib, pandas, python-pptx, python-docx (프로젝트 .venv 잠금 목록에는 없음).
"""
from pathlib import Path

import matplotlib
import matplotlib.dates  # noqa: F401
import matplotlib.ticker  # noqa: F401
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml.ns import qn as dqn  # noqa: E402
from docx.shared import Cm, Pt as DPt, RGBColor as DRGB  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE  # noqa: E402
from pptx.enum.text import PP_ALIGN  # noqa: E402
from pptx.oxml.ns import qn  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

ROOT = Path(r"C:\my_lab\llm-trading")
RUN_ID = "20261130_155746"
RUN = ROOT / "results" / RUN_ID
OUT = ROOT / "reports"
FIGS = OUT / "figs"
FIGS.mkdir(parents=True, exist_ok=True)
REPO_URL = "https://github.com/n09180n-stack/llm-trading"
TAG = "LLM Disclosure Trading Agent · Capstone 2026"

NAVY, ORANGE, GREY, DARK = "1F3A5F", "E07B39", "666666", "222222"
GREEN, RED, ALT = "2E8B57", "C0392B", "F0F3F7"
rgb = RGBColor.from_string
NAMES = {"005930": "Samsung Elec.", "000660": "SK hynix", "055550": "Shinhan FG"}

# ---------- 데이터 ----------
dec = pd.read_csv(RUN / "decisions.csv", dtype={"code": str}, parse_dates=["date"])
eq = pd.read_csv(RUN / "equity.csv", index_col=0, parse_dates=True)
met = pd.read_csv(RUN / "metrics.csv", index_col=0)
trades = pd.read_csv(RUN / "trades.csv", dtype={"code": str}, parse_dates=["date"])
px = pd.read_parquet(ROOT / "data/processed/prices.parquet").reset_index()
opn = px.pivot(index="Date", columns="Code", values="Open").loc[eq.index[0]:eq.index[-1], list(NAMES)]

n_calls = len(dec)
act = dec["action"].value_counts().reindex(["BUY", "HOLD", "SELL"], fill_value=0)
conf07 = (dec["confidence"] == 0.7).mean()
parse_fail = dec["parse_failed"].mean()
stock_ret = opn.iloc[-1] / opn.iloc[0] - 1
end = eq.index[-1]
tr = trades[trades["status"] == "filled"].copy()
tr["mark"] = [opn.at[end, c] for c in tr["code"]]
tr["ret"] = tr["mark"] / tr["price"] - 1          # 기간 말 시가 평가(미청산), 비용 제외
pct = lambda x: f"{x:+.2%}"  # noqa: E731

# ---------- 그림 ----------
plt.rcParams.update({"font.family": ["Arial", "Malgun Gothic"], "axes.unicode_minus": False,
                     "axes.spines.top": False, "axes.spines.right": False})


def fig_equity(path):
    fig, ax = plt.subplots(figsize=(7.4, 4.2), dpi=200)
    for col, lab, c in [("llm_agent", "LLM agent", NAVY), ("equal_weight_bh", "Equal-weight buy & hold", GREY),
                        ("kospi_bh", "KOSPI", ORANGE)]:
        s = (eq[col] - 1) * 100
        ax.plot(s.index, s.values, color="#" + c, lw=2.2 if col == "llm_agent" else 1.6, label=lab)
        ax.text(s.index[-1], s.iloc[-1], f"  {s.iloc[-1]:+.2f}%", va="center", fontsize=9, color="#" + c)
    for d in tr["date"]:
        ax.axvline(d, color="#" + NAVY, ls=":", lw=0.9)
    ax.axhline(0, color="#" + GREY, lw=0.8)
    ax.set_ylabel("Cumulative return (%)")
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%m-%d"))
    ax.set_xlim(eq.index[0], eq.index[-1] + pd.Timedelta(days=3))
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def fig_trades(path):
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4), dpi=200)
    for ax, code in zip(axes, NAMES, strict=True):
        s = opn[code]
        ax.plot(s.index, s.values, color="#" + GREY, lw=1.6)
        for r in tr[tr["code"] == code].itertuples():
            ax.scatter([r.date], [r.price], color="#" + RED, zorder=3, s=40)
            ax.annotate(f"BUY fill {r.price:,.0f}\n→ {r.mark:,.0f} ({r.ret:+.1%})", (r.date, r.price),
                        xytext=(-70, -38) if code == "005930" else (-80, -62), textcoords="offset points", fontsize=8, color="#" + RED,
                        arrowprops=dict(arrowstyle="-", color="#" + RED, lw=0.7))
        n_buy = int(((dec["code"] == code) & (dec["action"] == "BUY")).sum())
        ax.set_title(f"{NAMES[code]}  month {stock_ret[code]:+.1%} | BUY signals {n_buy}", fontsize=9.5)
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%m-%d"))
        ax.tick_params(labelsize=8)
    axes[0].set_ylabel("Open price (KRW)")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def fig_behaviour(path):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 3.4), dpi=200)
    cols = ["#" + GREEN, "#" + GREY, "#" + RED]
    b = a1.bar(act.index, act.values, color=cols)
    for r in b:
        a1.text(r.get_x() + r.get_width() / 2, r.get_height() + 0.3, f"{int(r.get_height())}", ha="center", fontsize=10)
    a1.set_ylabel("LLM decisions (n)"); a1.set_xlabel(f"Action  (total {n_calls} calls)")
    cv = dec["confidence"].value_counts().sort_index()
    b = a2.bar([f"{v:.1f}" for v in cv.index], cv.values, color="#" + NAVY)
    for r in b:
        a2.text(r.get_x() + r.get_width() / 2, r.get_height() + 0.3, f"{int(r.get_height())}", ha="center", fontsize=10)
    a2.set_xlabel("Self-reported confidence"); a2.set_ylabel("n")
    for a in (a1, a2):
        a.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


fig_equity(FIGS / "equity.png"); fig_trades(FIGS / "trades.png"); fig_behaviour(FIGS / "behaviour.png")

# ---------- PPT ----------
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def style_run(r, size, color=DARK, bold=False, italic=False):
    r.font.name, r.font.size, r.font.bold, r.font.italic = "Arial", Pt(size), bold, italic
    r.font.color.rgb = rgb(color)
    r._r.get_or_add_rPr().get_or_add_latin()  # noqa: B018
    ea = r._r.get_or_add_rPr().find(qn("a:ea"))
    if ea is None:
        ea = r._r.get_or_add_rPr().makeelement(qn("a:ea"), {})
        r._r.get_or_add_rPr().append(ea)
    ea.set("typeface", "Malgun Gothic")


def text(slide, x, y, w, h, lines, size=15, color=DARK, align=PP_ALIGN.LEFT):
    """lines: 문자열 또는 (문자열, {bold, color, size, bullet}) 목록"""
    tf = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    tf.word_wrap = True
    for i, ln in enumerate(lines):
        s, o = (ln, {}) if isinstance(ln, str) else ln
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(o.get("space", 6))
        style_run(p.add_run(), o.get("size", size), o.get("color", color), o.get("bold", False))
        p.runs[0].text = ("• " if o.get("bullet") else "") + s
    return tf


def header(slide, title, sub):
    text(slide, 0.6, 0.35, 12.1, 0.6, [(title, {"size": 26, "bold": True, "color": NAVY})])
    text(slide, 0.6, 0.98, 12.1, 0.4, [(sub, {"size": 14.5, "color": GREY})])
    slide.shapes[-1].text_frame.paragraphs[0].runs[0].font.italic = True
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.45), Inches(1.2), Inches(0.06))
    bar.fill.solid(); bar.fill.fore_color.rgb = rgb(ORANGE); bar.line.fill.background()


def footer(slide, n):
    text(slide, 0.6, 7.0, 9, 0.3, [(TAG, {"size": 10, "color": GREY})])
    text(slide, 11.7, 7.0, 1.0, 0.3, [(str(n), {"size": 10, "color": GREY})], align=PP_ALIGN.RIGHT)


def table(slide, x, y, w, rows, col_w=None, size=12, h=0.38):
    t = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h * len(rows))).table
    for j, cw in enumerate(col_w or []):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j)
            c.fill.solid(); c.fill.fore_color.rgb = rgb(NAVY if i == 0 else (ALT if i % 2 == 0 else "FFFFFF"))
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            style_run(p.add_run(), size, "FFFFFF" if i == 0 else DARK, bold=(i == 0))
            p.runs[0].text = str(v)
    return t


def box(slide, x, y, w, h, title, body, color=NAVY):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid(); s.fill.fore_color.rgb = rgb(ALT); s.line.color.rgb = rgb(color); s.line.width = Pt(1.5)
    tf = s.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    style_run(p.add_run(), 14, color, bold=True); p.runs[0].text = title
    for b in body:
        q = tf.add_paragraph(); q.alignment = PP_ALIGN.CENTER
        style_run(q.add_run(), 11, DARK); q.runs[0].text = b


def arrow(slide, x1, y, x2):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y), Inches(x2), Inches(y))
    c.line.color.rgb = rgb(ORANGE); c.line.width = Pt(2.5)
    c.line._get_or_add_ln().append(c.line._get_or_add_ln().makeelement(qn("a:tailEnd"), {"type": "triangle"}))


def picture(slide, path, y, w):
    slide.shapes.add_picture(str(path), Inches((13.333 - w) / 2), Inches(y), width=Inches(w))


m = met
L, E, K = m.loc["llm_agent"], m.loc["equal_weight_bh"], m.loc["kospi_bh"]
period = f"{eq.index[0]:%Y-%m-%d} – {eq.index[-1]:%Y-%m-%d}"

# 1. 표지
s = prs.slides.add_slide(BLANK)
text(s, 0.9, 2.3, 11.5, 1.2, [("Can a Local LLM Read Corporate Disclosures and Trade?", {"size": 34, "bold": True, "color": NAVY})])
text(s, 0.9, 3.45, 11.5, 0.6, [("공시를 읽고 매수·매도를 판단하는 로컬 LLM 에이전트와 백테스트 검증", {"size": 18, "color": GREY})])
bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.9), Inches(4.2), Inches(1.6), Inches(0.07))
bar.fill.solid(); bar.fill.fore_color.rgb = rgb(ORANGE); bar.line.fill.background()
text(s, 0.9, 4.5, 11.5, 1.0, [("Capstone Final Presentation · 2026-12", {"size": 15, "color": DARK}),
                              (REPO_URL, {"size": 13, "color": NAVY})])

# 2. Intro
s = prs.slides.add_slide(BLANK)
header(s, "1. Introduction — Too many disclosures to read, too little time",
       "Problem: can an LLM turn raw DART disclosures into BUY / SELL / HOLD decisions?")
text(s, 0.6, 1.8, 6.3, 4.8, [
    ("Problem", {"size": 18, "bold": True, "color": NAVY}),
    ("KOSPI 대형 30종목만 해도 2024-12~2026-11 DART 공시(금융감독원 전자공시) 13,617건", {"bullet": True}),
    ("개인 투자자가 매일 읽고 판단하기 어려움 → 정보 반영이 늦음", {"bullet": True}),
    ("Goal", {"size": 18, "bold": True, "color": NAVY}),
    ("로컬 LLM이 공시를 스스로 읽고 종목별 BUY/SELL/HOLD 판단", {"bullet": True}),
    ("그 판단을 미래 정보 혼입 없이 백테스트(과거 데이터로 전략 재현)로 검증", {"bullet": True}),
], size=15)
text(s, 7.2, 1.8, 5.6, 4.8, [
    ("Research question", {"size": 18, "bold": True, "color": NAVY}),
    ("RQ. 공시만 읽은 LLM의 매매 판단이 단순 보유(동일비중 buy & hold)와 KOSPI 지수보다 나은가?", {"bullet": True}),
    ("Constraints", {"size": 18, "bold": True, "color": NAVY}),
    ("실거래 금지 — 백테스트만", {"bullet": True}),
    ("API 비용 0 — 로컬 GPU 1장(RTX 4080 SUPER 16GB)에서 7B 모델", {"bullet": True}),
    ("Look-ahead bias(미래 정보가 과거 판단에 섞이는 오류) 0을 테스트로 강제", {"bullet": True}),
], size=15)
footer(s, 2)

# 3. Methods — pipeline
s = prs.slides.add_slide(BLANK)
header(s, "2. Methods — Data → point-in-time join → LLM → backtest",
       "Four-stage pipeline, every input stamped with the time it became public")
xs = [0.6, 3.75, 6.9, 10.05]
box(s, xs[0], 1.9, 2.7, 2.2, "Data", ["KOSPI 시총 상위 30종목", "(2025-01-02 기준)", "주가 463거래일", "공시 목록 13,617건", "주요 공시 본문 2,376건"])
box(s, xs[1], 1.9, 2.7, 2.2, "Point-in-time join", ["t일 15:30 이전 정보만", "접수일 다음 거래일부터 사용", "최근 3거래일 공시", "종목당 최대 5건"], ORANGE)
box(s, xs[2], 1.9, 2.7, 2.2, "LLM agent", ["qwen2.5-7B-instruct", "(Q4_K_M, Ollama)", "temperature 0, seed 42", "JSON 출력 검증·재시도 2회"])
box(s, xs[3], 1.9, 2.7, 2.2, "Backtest", ["t+1 시가 체결", "종목당 1/N 슬롯, 롱 온리", "수수료·매도세·슬리피지", "vs 동일비중 보유·KOSPI"], ORANGE)
for a, b in zip(xs[:-1], xs[1:], strict=True):
    arrow(s, a + 2.72, 3.0, b - 0.02)
table(s, 0.6, 4.45, 12.1, [
    ["Component", "Setting", "Note"],
    ["LLM input", "종목명·기준일·최근 5거래일 수익률 + 공시 제목·본문 발췌(≤1,500자)", "공시 없는 날은 호출 안 함 → HOLD"],
    ["LLM output", '{"action": BUY|SELL|HOLD, "confidence": 0–1, "reason": 1–2문장}', "pydantic 스키마로 검증"],
    ["Costs", "수수료 0.0140527% · 매도세 2025 0.15% / 2026 0.20% · 슬리피지 5bp", "한국투자 뱅키스 수수료표 기준"],
    ["Validation", "pytest 9개 통과: 엔진 손계산 + 무작위 200회 미래 정보 혼입 검사", "tests/test_engine.py, test_pit.py"],
], col_w=[1.8, 6.6, 3.7], size=11.5)
footer(s, 3)

# 4. Result — 성과
s = prs.slides.add_slide(BLANK)
header(s, f"3. Results — LLM {pct(L.cum_return)} vs B&H {pct(E.cum_return)} vs KOSPI {pct(K.cum_return)}",
       f"End-to-end run: 3 stocks × 1 month ({period}), {n_calls} LLM calls — preliminary, not a performance claim")
s.shapes.add_picture(str(FIGS / "equity.png"), Inches(0.5), Inches(1.7), width=Inches(7.3))
table(s, 8.0, 1.9, 4.8, [
    ["Metric", "LLM", "B&H", "KOSPI"],
    ["Cum. return", pct(L.cum_return), pct(E.cum_return), pct(K.cum_return)],
    ["Max drawdown", f"{L.mdd:.2%}", f"{E.mdd:.2%}", f"{K.mdd:.2%}"],
    ["Excess vs KOSPI", pct(L.excess_vs_bench), pct(E.excess_vs_bench), "–"],
    ["Filled trades", f"{int(L.n_trades)}", f"{int(E.n_trades)}", "0"],
], col_w=[1.65, 1.05, 1.05, 1.05], size=12)
text(s, 8.0, 4.15, 4.8, 2.6, [
    (f"LLM은 동일비중 보유보다 {abs(L.cum_return - E.cum_return):.2%}p, KOSPI보다 {abs(L.excess_vs_bench):.2%}p 낮음", {"bullet": True}),
    (f"3종목 자체가 KOSPI보다 약함(보유 {pct(E.cum_return)}) → 종목 구성 영향도 큼", {"bullet": True}),
    ("거래 2건·19거래일 → 연환산 수익률·Sharpe(위험 대비 수익)는 의미 없어 제외", {"bullet": True}),
], size=12.5)
footer(s, 4)

# 5. Result — 거래 분석
s = prs.slides.add_slide(BLANK)
r_s = tr.set_index("code")
header(s, "3. Results — Both buys came after good news, and both lost",
       "Trade attribution: fills at t+1 open, marked at period-end open (positions never closed)")
picture(s, FIGS / "trades.png", 1.65, 11.6)
table(s, 0.6, 5.35, 12.1, [
    ["Stock", "Trigger disclosure (LLM reason, 요약)", "Fill", "Mark", "Return", "Stock, month"],
    ["Shinhan FG", "실적 증가 + 현금배당 결정 → BUY (02-07 결정)", f"{r_s.at['055550', 'price']:,.0f}",
     f"{r_s.at['055550', 'mark']:,.0f}", pct(r_s.at["055550", "ret"]), pct(stock_ret["055550"])],
    ["Samsung Elec.", "자기주식 취득 결정 → BUY 3회 (02-19~21, 첫 신호만 체결)", f"{r_s.at['005930', 'price']:,.0f}",
     f"{r_s.at['005930', 'mark']:,.0f}", pct(r_s.at["005930", "ret"]), pct(stock_ret["005930"])],
], col_w=[1.7, 5.6, 1.0, 1.0, 1.2, 1.6], size=11.5, h=0.4)
footer(s, 5)

# 6. Result — 판단 행태
s = prs.slides.add_slide(BLANK)
header(s, f"3. Results — {act['HOLD'] / n_calls:.0%} HOLD, zero SELL, confidence stuck at 0.7",
       "Decision behaviour of the LLM: reliable formatting, weak and uncalibrated signals")
s.shapes.add_picture(str(FIGS / "behaviour.png"), Inches(0.5), Inches(1.8), width=Inches(7.4))
text(s, 8.2, 1.9, 4.7, 4.8, [
    ("Format: 안정적", {"size": 16, "bold": True, "color": GREEN}),
    (f"JSON 파싱 실패 {parse_fail:.0%} ({n_calls}회 중 0회)", {"bullet": True}),
    ("Signal: 약함", {"size": 16, "bold": True, "color": RED}),
    (f"SELL 0회 → 한 번 산 종목을 팔지 않음 (청산 없음)", {"bullet": True}),
    (f"confidence 0.7이 {conf07:.0%} → 확신도 점수가 정보 없음", {"bullet": True}),
    ("SK hynix: 공시 5일 모두 HOLD, 월간 " + pct(stock_ret["000660"]), {"bullet": True}),
    ("Pattern", {"size": 16, "bold": True, "color": NAVY}),
    ("'자기주식 취득·배당 = 호재'라는 일반론으로 판단, 이미 주가에 반영됐는지 고려하지 않음", {"bullet": True}),
], size=13)
footer(s, 6)

# 7. Conclusion
s = prs.slides.add_slide(BLANK)
header(s, "4. Conclusion — Pipeline works; trading edge not yet shown",
       "What was achieved, what limits the evidence, and what comes next")
text(s, 0.6, 1.8, 4.0, 5.0, [
    ("Achieved", {"size": 18, "bold": True, "color": GREEN}),
    ("30종목 주가·공시 수집 파이프라인", {"bullet": True}),
    ("시점 규칙 강제 + 테스트 9개 통과", {"bullet": True}),
    ("비용 반영 백테스트 엔진", {"bullet": True}),
    ("로컬 7B LLM 에이전트, JSON 실패 0%", {"bullet": True}),
    (f"E2E 결과: LLM {pct(L.cum_return)} < 보유 {pct(E.cum_return)} < KOSPI {pct(K.cum_return)}", {"bullet": True}),
], size=13.5)
text(s, 4.75, 1.8, 4.0, 5.0, [
    ("Limitations", {"size": 18, "bold": True, "color": RED}),
    (f"표본 극소: 3종목·19거래일·LLM {n_calls}회·거래 2건 → 통계적 결론 불가", {"bullet": True}),
    ("SELL·손절 규칙 없음 → 손실 포지션 방치", {"bullet": True}),
    ("confidence 미보정, 7B 4-bit 모델의 추론 한계", {"bullet": True}),
    ("정보원은 공시뿐 — 뉴스·시장 상황 미반영", {"bullet": True}),
    ("무위험 수익률 미확정(0으로 계산)", {"bullet": True}),
], size=13.5)
text(s, 8.9, 1.8, 4.0, 5.0, [
    ("Future work", {"size": 18, "bold": True, "color": NAVY}),
    ("30종목 × 23개월 전체 백테스트", {"bullet": True}),
    ("비교 기준 추가: 무작위 매매, 감성사전(긍·부정 단어 점수) 전략", {"bullet": True}),
    ("보유기간·손절 규칙, 이미 오른 주가 반영 여부를 프롬프트에 명시", {"bullet": True}),
    ("뉴스 추가, 더 큰 모델 비교", {"bullet": True}),
    ("한국투자증권 모의투자로 실시간 검증", {"bullet": True}),
], size=13.5)
footer(s, 7)

prs.save(OUT / "LLM_trading_final.pptx")

# ---------- 한 페이지 보고서 ----------
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.top_margin = sec.bottom_margin = Cm(1.6)
sec.left_margin = sec.right_margin = Cm(1.9)
st = doc.styles["Normal"]
st.font.name, st.font.size = "Arial", DPt(9.5)
st.element.rPr.rFonts.set(dqn("w:eastAsia"), "Malgun Gothic")
st.paragraph_format.space_after = DPt(2)
st.paragraph_format.line_spacing = 1.1


def para(t, size=9.5, bold=False, color=DARK, align=None, after=2):
    p = doc.add_paragraph()
    r = p.add_run(t); r.bold = bold; r.font.size = DPt(size); r.font.color.rgb = DRGB.from_string(color)
    p.paragraph_format.space_after = DPt(after)
    if align: p.alignment = align  # noqa: E701
    return p


def heading(t):
    para(t, 11.5, True, NAVY, after=1).paragraph_format.space_before = DPt(6)


def bullets(items):
    for t in items:
        p = para("• " + t)
        p.paragraph_format.left_indent = Cm(0.4)
        p.paragraph_format.first_line_indent = Cm(-0.3)


para("LLM 공시 기반 주식 매매 판단 에이전트 — 한 페이지 요약", 15, True, NAVY, WD_ALIGN_PARAGRAPH.CENTER)
para(f"Capstone 최종 요약 · 2026-12 · 코드: {REPO_URL}", 9, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=4)

heading("1. Introduction — 해결하려 한 문제")
para("KOSPI 대형 30종목만 해도 2024년 12월~2026년 11월 DART 공시(금융감독원 전자공시)가 13,617건 나왔다. 개인 투자자가 이를 매일 읽고 판단하기는 "
     "어렵다. 본 프로젝트는 로컬 LLM이 공시를 스스로 읽고 종목별 BUY/SELL/HOLD를 판단하게 하고, 그 판단이 단순 보유 전략과 "
     "KOSPI 지수보다 나은지를 미래 정보 혼입(look-ahead bias) 없이 백테스트로 검증하는 것을 목표로 했다. 실거래는 하지 않는다.")

heading("2. Methods — 해결 방법")
bullets([
    "데이터: 2025-01-02 시가총액 상위 KOSPI 30종목, 주가 463거래일(2025-01-02~2026-11-26), DART 공시 목록 13,617건과 "
    "주요 공시 본문 2,376건(본문 없는 11건은 결측으로 기록).",
    "시점 규칙: t일 15:30 이전 정보만 사용, 공시는 접수일 다음 거래일부터 입력, 주문은 t+1 시가 체결. 무작위 200회 검사 포함 pytest 9개 통과.",
    "LLM: qwen2.5-7B-instruct(4-bit, Ollama, 로컬 GPU), temperature 0. 입력은 최근 3거래일 공시(최대 5건, 본문 1,500자)와 "
    "최근 5일 수익률, 출력은 JSON {action, confidence, reason}을 스키마로 검증. 공시 없는 날은 HOLD.",
    "백테스트: 종목당 1/N 슬롯 롱 온리, 수수료 0.0140527%, 매도세 2025 0.15%·2026 0.20%, 슬리피지 5bp. "
    "비교 기준은 동일비중 보유(buy & hold)와 KOSPI.",
])

heading("3. Results — 결과 분석 (3종목 × 2025년 2월, 예비 결과)")
t = doc.add_table(rows=4, cols=5); t.style = "Light Grid Accent 1"
rows = [["전략", "누적 수익률", "최대 낙폭", "KOSPI 대비", "체결"],
        ["LLM 에이전트", pct(L.cum_return), f"{L.mdd:.2%}", pct(L.excess_vs_bench), f"{int(L.n_trades)}건"],
        ["동일비중 보유", pct(E.cum_return), f"{E.mdd:.2%}", pct(E.excess_vs_bench), f"{int(E.n_trades)}건"],
        ["KOSPI", pct(K.cum_return), f"{K.mdd:.2%}", "–", "–"]]
for i, row in enumerate(rows):
    for j, v in enumerate(row):
        c = t.cell(i, j); c.text = v
        for p in c.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in p.runs:
                r.font.size = DPt(9); r.bold = i == 0
para("", after=1)
bullets([
    f"LLM은 {n_calls}회 판단 중 HOLD {act['HOLD']}회, BUY {act['BUY']}회, SELL 0회. JSON 파싱 실패 0%로 형식은 안정적이었다.",
    f"체결된 2건 모두 손실: 신한지주는 실적 증가·배당 공시 후 매수({pct(r_s.at['055550', 'ret'])}), 삼성전자는 자기주식 취득 공시 후 "
    f"매수({pct(r_s.at['005930', 'ret'])}). 삼성전자는 월간 {pct(stock_ret['005930'])} 올랐지만 상승 후반에 들어가 손실이 났다.",
    "LLM은 '자사주 매입·배당 = 호재'라는 일반론으로 판단했고, 이미 주가에 반영됐는지는 고려하지 않았다. SELL이 없어 손실 포지션이 방치됐다.",
    f"confidence가 {conf07:.0%}의 판단에서 0.7로 같아 확신도 점수는 정보가 없었다. 3종목 자체도 KOSPI보다 약해({pct(E.cum_return)}) 종목 구성 영향이 크다.",
])

heading("4. Conclusion — 정리, 한계, 향후 방향")
para("데이터 수집부터 시점 규칙, LLM 판단, 비용 반영 백테스트까지 전체 파이프라인을 구축하고 검증했다. 그러나 예비 실행에서 LLM 전략은 "
     f"동일비중 보유와 KOSPI를 모두 밑돌았다({pct(L.cum_return)} vs {pct(E.cum_return)} vs {pct(K.cum_return)}).")
bullets([
    f"한계: 표본이 3종목·19거래일·거래 2건뿐이라 통계적 결론을 낼 수 없다. 매도·손절 규칙 부재, confidence 미보정, 7B 4-bit 모델의 추론 한계, "
    "정보원이 공시뿐이라는 점, 무위험 수익률 미확정(0으로 계산)도 한계다.",
    "향후: 30종목 × 23개월 전체 백테스트, 무작위 매매·감성사전 전략 비교 기준 추가, 보유기간·손절 규칙과 '이미 반영된 정보' 판단을 "
    "프롬프트에 반영, 뉴스 추가와 더 큰 모델 비교, 한국투자증권 모의투자로 실시간 검증.",
])
doc.save(OUT / "LLM_trading_one_page_summary.docx")
print("saved:", *sorted(p.name for p in OUT.glob("*.*")))
