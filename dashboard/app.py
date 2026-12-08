"""Local read-only monitoring of an EA chart and offline backtest reports."""

import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from time import time
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

from aurum.config import load_config
from aurum.monitoring import MonitorError, load_backtest, load_snapshot

ROOT = Path(__file__).resolve().parents[1]
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def utc(value: int | None) -> str:
    return (
        "—"
        if value is None
        else (EPOCH + timedelta(seconds=value)).strftime("%Y-%m-%d %H:%M:%S UTC")
    )


def scalar(value: float | int | None) -> str:
    return "—" if value is None else f"{value:,.6g}"


@st.fragment(run_every="5s")
def monitor(path: Path | None, symbol: str | None) -> None:
    st.header("Sinyal dan risiko EA")
    if symbol is None:
        st.warning("WAIT · CONFIG_INVALID")
        return
    if path is None:
        st.warning("WAIT · SNAPSHOT_NOT_CONFIGURED")
        st.info("Atur AURUM_DASHBOARD_SNAPSHOT untuk membaca snapshot dari EA.")
        return
    try:
        snapshot = load_snapshot(path, symbol, now=int(time()))
    except MonitorError as exc:
        st.warning(f"WAIT · {exc}")
        st.info("Belum ada snapshot MT5 yang dapat digunakan.")
        return

    account = snapshot["account"]
    connection = "Terhubung" if snapshot["connected"] else "Terputus"
    leverage = f"1:{account['leverage']}" if account["leverage"] else "—"
    st.caption(
        f"Snapshot EA · {connection} · {snapshot['mode']} · {symbol} M15 · "
        f"{account['type']} · {account['login']} / {account['server']} · leverage {leverage}"
    )
    st.subheader(snapshot["action"])
    st.caption(
        f"Keputusan {utc(snapshot['decision_utc'])} · "
        f"Snapshot {utc(snapshot['observed_utc'])} · Berlaku sampai {utc(snapshot['expiry_utc'])}"
    )
    if snapshot["reasons"]:
        st.warning(" · ".join(snapshot["reasons"]))
    ai = snapshot["ai"]
    prediction = ai["prediction"]
    ai_mode = "AI wajib" if ai["required"] else "AI opsional"
    st.write(f"{ai_mode} · {ai['status']}")
    if prediction is not None:
        if int(time()) < prediction["expiry_utc"]:
            st.write(
                f"Model {prediction['model'][:12]} · {prediction['action']} · "
                f"BUY {prediction['p_buy']:.1%} · SELL {prediction['p_sell']:.1%} · "
                f"WAIT {prediction['p_wait']:.1%}"
            )
        else:
            st.caption("Probabilitas AI sudah kedaluwarsa.")
    if (plan := snapshot["plan"]) is not None:
        st.caption("RULES_PLUS_ML" if prediction is not None else "RULES_ONLY")
        zone, stop, target, sizing = st.columns(4)
        zone.metric("Zona entry", f"{scalar(plan['zone_low'])} — {scalar(plan['zone_high'])}")
        stop.metric("Stop loss", scalar(plan["sl"]))
        target.metric("Take profit", scalar(plan["tp"]))
        sizing.metric("Lot indikatif", scalar(plan["lots"]))
        st.write(
            f"Entry indikatif {scalar(plan['entry'])} · R:R {scalar(plan['rr'])} · "
            f"Estimasi risiko {scalar(plan['risk'])} · Estimasi margin {scalar(plan['margin'])}"
        )
        st.caption("Nilai harga berasal dari rencana EA. Fill aktual dapat berbeda.")

    safety = snapshot["safety"]
    with st.expander("Pemeriksaan keselamatan", expanded=True):
        st.write(
            f"Kill switch {'AKTIF' if safety['kill_switch'] else 'NONAKTIF'} · "
            f"News {safety['news']} · Spread {safety['spread']} · Sesi {safety['session']}"
        )
        if safety["risk"] is not None:
            st.table([safety["risk"]])
        else:
            st.caption("Status risiko akun belum tersedia.")
    if (market := snapshot["market"]) is not None:
        with st.expander("Konteks candle tertutup"):
            st.write(
                f"{market['regime']} · {market['direction']} · {market['setup']} · "
                f"{market['setup_status']}"
            )
            score = market["score"]
            st.write(f"Skor teknikal {scalar(score if score >= 0 else None)}")
            st.table(market["frames"])


def comparison(strategies: dict[str, Any]) -> list[dict[str, str | int]]:
    rows = []
    for name, strategy in strategies.items():
        metrics = strategy["metrics"]
        rate = metrics["win_rate"]
        rows.append(
            {
                "Strategi": name,
                "Trade": metrics["trade_count"],
                "Net P/L": scalar(metrics["net_pl"]),
                "Win rate": "—" if rate is None else f"{rate:.1%}",
                "Profit factor": scalar(metrics["profit_factor"]),
                "Expectancy R": scalar(metrics["expectancy_r"]),
                "Drawdown maks.": scalar(metrics["max_drawdown"]),
                "Drawdown maks. (%)": scalar(metrics["max_drawdown_percent"]),
            }
        )
    return rows


def backtest(path: Path) -> None:
    st.header("Backtest dan jurnal simulasi")
    if st.button("Muat ulang laporan backtest"):
        st.rerun()
    try:
        report = load_backtest(path)
    except MonitorError as exc:
        st.info(f"NO VALIDATED BACKTEST · {exc}")
        return
    receipt = "receipt OOS tersedia" if report["oos_report_sha256"] else "sumber replay deklaratif"
    st.caption(
        f"SIMULASI OFFLINE · {report['symbol']} M15 · {report['provider']} · "
        f"{utc(report['start_utc'])} sampai {utc(report['end_utc'])} · "
        f"{report['currency']} · {receipt}"
    )
    spread = scalar(report["spread_points"]) if report["spread_points"] is not None else "historis"
    st.caption(
        f"Spread {spread} poin · "
        f"Slippage per sisi {scalar(report['slippage_points_per_side'])} poin · "
        f"Komisi round trip per lot {scalar(report['commission_round_trip_per_lot'])} · "
        f"Event swap {report['swap_events']}"
    )
    strategies = report["strategies"]
    st.dataframe(comparison(strategies), hide_index=True)
    selected = st.selectbox("Strategi untuk kurva dan jurnal", tuple(strategies))
    strategy = strategies[selected]
    curve = pd.DataFrame(strategy["equity"])
    curve["UTC"] = pd.to_datetime(curve["time_utc"], unit="s", utc=True)
    left, right = st.columns(2)
    left.subheader(f"Ekuitas dan saldo ({report['currency']})")
    time_axis = alt.X("UTC:T", title="Waktu (UTC)", scale=alt.Scale(type="utc"))
    equity = curve.melt(
        id_vars="UTC", value_vars=["equity", "balance"], var_name="seri", value_name="nilai"
    )
    equity["seri"] = equity["seri"].map({"equity": "Ekuitas", "balance": "Saldo"})
    left.altair_chart(
        alt.Chart(equity)
        .mark_line(point=True)
        .encode(
            x=time_axis,
            y=alt.Y("nilai:Q", title=report["currency"], scale=alt.Scale(zero=False)),
            color=alt.Color("seri:N", title=None),
        ),
        use_container_width=True,
    )
    right.subheader("Drawdown (%)")
    right.altair_chart(
        alt.Chart(curve)
        .mark_line(point=True)
        .encode(
            x=time_axis,
            y=alt.Y("drawdown_percent:Q", title="Drawdown (%)"),
        ),
        use_container_width=True,
    )
    st.subheader("Trade simulasi")
    if strategy["trades"]:
        trades = pd.DataFrame(strategy["trades"])
        for key in ("decision_utc", "entry_utc", "exit_observed_utc"):
            trades[key] = trades[key].map(utc)
        st.dataframe(trades, hide_index=True)
    else:
        st.info("Strategi ini tidak mencatat trade pada periode laporan.")
    with st.expander("Provenance laporan"):
        st.text(f"Dataset SHA-256  {report['dataset_sha256']}")
        st.text(f"Settings SHA-256 {report['settings_sha256']}")
        st.text(f"Receipt OOS      {report['oos_report_sha256'] or '—'}")


st.set_page_config(page_title="Aurum — Monitoring", layout="wide")
st.title("Aurum Expert AI MT5")
st.caption("Monitoring lokal read-only")
config_path = ROOT / "config" / "default.yaml"
selected_symbol = None
try:
    settings = load_config(config_path)
    selected_symbol = replace(
        settings, symbol=os.environ.get("AURUM_DASHBOARD_SYMBOL", settings.symbol)
    ).symbol
    config_hash = sha256(config_path.read_bytes()).hexdigest()
except (OSError, ValueError):
    st.error("Konfigurasi Python tidak dapat digunakan · CONFIG_INVALID")
else:
    with st.expander("Konfigurasi Python read-only"):
        st.caption(f"config/default.yaml · SHA-256 {config_hash}")
        st.caption("Sumber pengaturan EA adalah input atau preset di MetaTrader 5.")
        st.json(settings.to_dict())

snapshot_path = os.environ.get("AURUM_DASHBOARD_SNAPSHOT")
report_path = Path(os.environ.get("AURUM_DASHBOARD_BACKTEST") or ROOT / "reports" / "backtest.json")
signal_tab, research_tab = st.tabs(("Monitor EA", "Riset offline"))
with signal_tab:
    monitor(Path(snapshot_path) if snapshot_path else None, selected_symbol)
with research_tab:
    backtest(report_path)
