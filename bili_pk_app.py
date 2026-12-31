import json
from pathlib import Path
import pandas as pd
import requests
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
BASELINE_FILE = BASE_DIR / "bili_baseline.json"
LIVE_FILE = BASE_DIR / "bili_pk_live.json"

DEFAULT_GITHUB_REPO = "hong081210-cmyk/bili-pk-live"
DEFAULT_GITHUB_BRANCH = "main"
RAW_LIVE_URL = (
    f"https://raw.githubusercontent.com/{DEFAULT_GITHUB_REPO}/"
    f"{DEFAULT_GITHUB_BRANCH}/bili_pk_live.json"
)

st.set_page_config(page_title="B站双队播放量 PK", layout="wide")

st.markdown(
    """
    <style>
      .pk-card {
        border-radius: 14px;
        padding: 18px 20px;
        border: 1px solid rgba(128,128,128,0.22);
        background: rgba(255,255,255,0.03);
      }
      .pk-title { font-size: 1.15rem; font-weight: 700; margin-bottom: 6px; }
      .pk-big { font-size: 2.2rem; font-weight: 800; line-height: 1.15; }
      .pk-sub { font-size: 0.9rem; opacity: 0.8; margin-top: 6px; }
    </style>
    """,
    unsafe_allow_html=True,
)

# 1. 初始基线粘贴锁定入口
if not BASELINE_FILE.exists():
    st.title("B站双队播放量 PK — 锁定初始基线")
    st.warning("尚未检测到 `bili_baseline.json`。请先运行一次 `bili_snapshot.py`，把输出的 JSON 粘贴到下方并锁定。")
    raw_json = st.text_area(
        "粘贴初始播放量 JSON",
        height=260,
        placeholder='{"captured_at": "...", "teams": {...}}',
    )
    if st.button("锁定初始播放量", type="primary"):
        try:
            parsed = json.loads(raw_json.strip())
            if not isinstance(parsed, dict) or "teams" not in parsed:
                st.error("JSON 缺少 teams 字段，请完整复制 bili_snapshot.py 的输出。")
            else:
                BASELINE_FILE.write_text(
                    json.dumps(parsed, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                st.success("已锁定到 bili_baseline.json！正在进入看板...")
                st.rerun()
        except Exception as e:
            st.error(f"解析失败：{e}")
    st.stop()

baseline = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))

# 2. 侧边栏控制
with st.sidebar:
    st.header("数据源与控制")
    source_mode = st.radio(
        "读取方式",
        ["本地 bili_pk_live.json", "GitHub 远端同步版"],
        index=0,
    )
    if st.button("手动刷新"):
        st.rerun()

    st.divider()
    st.caption(f"基线锁定时间：{baseline.get('captured_at', '-')}")
    if st.button("重置基线（重新粘贴）"):
        BASELINE_FILE.unlink(missing_ok=True)
        st.rerun()

# 3. 加载实时数据
live_data = None
load_error = None
if source_mode == "本地 bili_pk_live.json":
    if LIVE_FILE.exists():
        try:
            live_data = json.loads(LIVE_FILE.read_text(encoding="utf-8"))
        except Exception as e:
            load_error = f"读取本地 bili_pk_live.json 失败：{e}"
    else:
        load_error = "本地还没有 bili_pk_live.json，请先启动 bili_poller.py。"
else:
    try:
        r = requests.get(RAW_LIVE_URL, params={"t": pd.Timestamp.now().timestamp()}, timeout=12)
        r.raise_for_status()
        live_data = r.json()
    except Exception as e:
        load_error = f"拉取 GitHub 远端数据失败：{e}"

st.title("智恩涵 vs 赵俊羽 · B站播放量 PK")

if load_error or not live_data:
    st.info(load_error or "暂无实时数据。")
    st.stop()

teams = live_data.get("teams") or {}
zhi = teams.get("zhi_enhan") or {"name": "智恩涵", "color": "#E53935", "avg_delta_view": 0, "total_delta_view": 0, "videos": []}
zhao = teams.get("zhao_junyu") or {"name": "赵俊羽", "color": "#10B981", "avg_delta_view": 0, "total_delta_view": 0, "videos": []}

st.caption(
    f"基线时间：{live_data.get('baseline_captured_at', '-')} ｜ "
    f"最新抓取：{live_data.get('update_time', '-')}"
)

# 4. 红绿双队核心 PK 卡（按平均播放量涨幅）
c1, c2 = st.columns(2)
for col, team in [(c1, zhi), (c2, zhao)]:
    color = team.get("color", "#888888")
    avg_delta = team.get("avg_delta_view", 0)
    total_delta = team.get("total_delta_view", 0)
    count = team.get("baseline_count", len(team.get("videos") or []))
    with col:
        st.markdown(
            f"""
            <div class="pk-card" style="border-left: 6px solid {color};">
              <div class="pk-title" style="color: {color};">{team.get("name", "")}</div>
              <div class="pk-big">+{avg_delta:,.2f} <span style="font-size:1rem;font-weight:500;">均涨</span></div>
              <div class="pk-sub">基线视频数：{count} 条 ｜ 累计净增：+{total_delta:,}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

diff = round(float(zhi.get("avg_delta_view", 0)) - float(zhao.get("avg_delta_view", 0)), 2)
if diff > 0:
    st.success(f"当前领先：**智恩涵** 均涨领先 **+{diff:,.2f}**")
elif diff < 0:
    st.success(f"当前领先：**赵俊羽** 均涨领先 **+{abs(diff):,.2f}**")
else:
    st.info("当前两队平均播放量涨幅持平。")

# 5. 单条视频明细
st.subheader("单条视频明细")
tab1, tab2 = st.tabs(["智恩涵（红）", "赵俊羽（翠绿）"])

for tab, team in [(tab1, zhi), (tab2, zhao)]:
    with tab:
        videos = team.get("videos") or []
        if not videos:
            st.write("暂无视频数据。")
        else:
            df = pd.DataFrame(videos)
            st.dataframe(df, use_container_width=True, hide_index=True)