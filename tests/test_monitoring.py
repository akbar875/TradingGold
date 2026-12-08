import json
from pathlib import Path

import pytest
from test_backtest import manifest

from aurum.cli import main
from aurum.monitoring import MonitorError, load_backtest, load_snapshot

ROOT = Path(__file__).resolve().parents[1]
NOW = 1_800_000_100
DECISION = 1_800_000_000


def snapshot():
    return {
        "kind": "aurum-dashboard",
        "schema_version": 1,
        "symbol": "XAUUSD",
        "timeframe": "M15",
        "observed_utc": NOW,
        "connected": True,
        "account": {"login": "***42", "server": "***01", "type": "DEMO", "leverage": 2000},
        "mode": "SIGNAL_ONLY",
        "action": "BUY",
        "reasons": [],
        "decision_utc": DECISION,
        "expiry_utc": NOW + 15,
        "plan": {
            "entry": 100.0,
            "zone_low": 99.6,
            "zone_high": 100.4,
            "sl": 99,
            "tp": 103,
            "rr": 2.1,
            "lots": 0.01,
            "risk": 4.5,
            "margin": 0.18,
        },
        "market": {
            "regime": "REGIME_TREND",
            "direction": "REGIME_DIRECTION_BUY",
            "setup": "TREND_PULLBACK",
            "setup_status": "SETUP_CONFIRMED",
            "score": 80,
            "frames": {
                "M15": {
                    "ema_fast": 3,
                    "ema_slow": 2,
                    "macd": 1,
                    "rsi": 54,
                    "adx": 23,
                    "atr": 1.2,
                    "spread": 0.01,
                },
                "H1": {"ema_fast": 3, "ema_slow": 2},
                "H4": {"ema_fast": 3, "ema_slow": 2},
            },
        },
        "ai": {"status": "ML_NOT_CONFIGURED", "required": False, "prediction": None},
        "safety": {
            "kill_switch": False,
            "news_required": True,
            "news": "CLEAR",
            "session": "CLEAR",
            "spread": "CLEAR",
            "risk": dict.fromkeys(
                ("daily", "history", "positions", "entries", "cooldown"), "RISK_ACCOUNT_READY"
            ),
        },
    }


def write(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def test_valid_rules_only_and_ai_confirmed_final_signal(tmp_path):
    path = tmp_path / "snapshot.json"
    raw = snapshot()
    raw["account"]["account_login"] = "1000000042"
    raw["account"]["account_server"] = "private-server"
    parsed = load_snapshot(write(path, raw), "XAUUSD", now=NOW)
    assert parsed["action"] == "BUY"
    assert parsed["plan"]["rr"] == 2.1
    assert parsed["account"] == {
        "login": "***42",
        "server": "***01",
        "type": "DEMO",
        "leverage": 2000,
    }
    raw["ai"] = {
        "status": "BRIDGE_VALID",
        "required": True,
        "prediction": {
            "action": "BUY",
            "model": "f" * 64,
            "expiry_utc": NOW + 15,
            "p_buy": 0.7,
            "p_sell": 0.1,
            "p_wait": 0.2,
        },
    }
    parsed = load_snapshot(write(path, raw), "XAUUSD", now=NOW)
    assert parsed["ai"]["prediction"]["p_buy"] == 0.7
    raw["ai"]["prediction"]["expiry_utc"] -= 1
    with pytest.raises(MonitorError, match="^SNAPSHOT_INVALID$"):
        load_snapshot(write(path, raw), "XAUUSD", now=NOW)


@pytest.mark.parametrize(
    ("fields", "value", "reason"),
    [
        (("schema_version",), True, "INVALID"),
        (("symbol",), "XAUUSDm", "SYMBOL_MISMATCH"),
        (("observed_utc",), NOW - 31, "STALE"),
        (("observed_utc",), NOW + 1, "STALE"),
        (("expiry_utc",), NOW, "INVALID"),
        (("decision_utc",), DECISION - 901, "INVALID"),
        (("connected",), False, "INVALID"),
        (("account", "login"), "1000000042", "INVALID"),
        (("account", "server"), "private-server", "INVALID"),
        (("safety", "news"), "UNKNOWN", "INVALID"),
        (("safety", "kill_switch"), True, "INVALID"),
        (("safety", "risk", "cooldown"), "LOSS_COOLDOWN", "INVALID"),
        (("ai", "required"), True, "INVALID"),
        (("plan", "sl"), 104, "INVALID"),
        (("plan", "margin"), float("nan"), "INVALID"),
        (("action",), "WAIT", "INVALID"),
    ],
)
def test_monitor_rejects_unsafe_or_malformed_snapshot(tmp_path, fields, value, reason):
    raw = snapshot()
    target = raw
    for name in fields[:-1]:
        target = target[name]
    target[fields[-1]] = value
    with pytest.raises(MonitorError, match=f"^SNAPSHOT_{reason}$"):
        load_snapshot(write(tmp_path / "snapshot.json", raw), "XAUUSD", now=NOW)


def test_snapshot_expires_at_boundary_and_missing_or_torn_files_fail_closed(tmp_path):
    path = tmp_path / "snapshot.json"
    with pytest.raises(MonitorError, match="^SNAPSHOT_MISSING$"):
        load_snapshot(path, "XAUUSD", now=NOW)
    with pytest.raises(MonitorError, match="^SNAPSHOT_EXPIRED$"):
        load_snapshot(write(path, snapshot()), "XAUUSD", now=NOW + 15)
    raw = snapshot()
    raw.update(action="WAIT", reasons=["BROKER_STOP_INVALID"], plan=None, expiry_utc=None)
    assert load_snapshot(write(path, raw), "XAUUSD", now=NOW)["plan"] is None
    original = path.read_text(encoding="utf-8")
    for broken in (original[:-8], '{"kind":"aurum-dashboard",' + original[1:]):
        path.write_text(broken, encoding="utf-8")
        with pytest.raises(MonitorError, match="^SNAPSHOT_INVALID$"):
            load_snapshot(path, "XAUUSD", now=NOW)


@pytest.fixture
def report_path(tmp_path, capsys):
    dataset = write(tmp_path / "dataset.json", manifest())
    path = tmp_path / "report.json"
    assert main(["backtest", "--dataset", str(dataset), "--output", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "BACKTESTED"
    return path


def test_backtest_consumes_cli_report_including_null_metrics_and_drawdown(report_path):
    report = load_backtest(report_path)
    assert report["currency"] == "USD"
    assert report["strategies"]["wait"]["metrics"]["profit_factor"] is None
    rules = report["strategies"]["rules_only"]
    assert len(rules["trades"]) == 2
    assert rules["metrics"]["max_drawdown"] == pytest.approx(
        max(point["drawdown"] for point in rules["equity"])
    )
    assert "server" not in report


@pytest.mark.parametrize("section", ["equity", "trades", "metrics", "envelope"])
def test_backtest_rejects_corrupt_or_inconsistent_report(report_path, section):
    raw = json.loads(report_path.read_bytes())
    strategy = raw["report"]["strategies"]["rules_only"]
    if section == "equity":
        strategy["equity"][1]["time_utc"] = strategy["equity"][0]["time_utc"]
    elif section == "trades":
        strategy["trades"][0]["side"] = "WAIT"
    elif section == "metrics":
        strategy["metrics"]["net_pl"] += 10
    else:
        raw["status"] = "NOT_READY"
    with pytest.raises(MonitorError, match="^BACKTEST_INVALID$"):
        load_backtest(write(report_path, raw))


def test_dashboard_runtime_offline_then_valid_then_stale(tmp_path, report_path, monkeypatch):
    app_test = pytest.importorskip("streamlit.testing.v1").AppTest
    live_path = tmp_path / "snapshot.json"
    monkeypatch.setattr(
        "aurum.monitoring.load_snapshot",
        lambda path, symbol, *, now: load_snapshot(path, symbol, now=NOW),
    )
    monkeypatch.setenv("AURUM_DASHBOARD_SNAPSHOT", str(live_path))
    monkeypatch.setenv("AURUM_DASHBOARD_BACKTEST", str(tmp_path / "missing.json"))
    monkeypatch.delenv("AURUM_DASHBOARD_SYMBOL", raising=False)
    app = app_test.from_file(str(ROOT / "dashboard" / "app.py"), default_timeout=40)
    app.run()
    assert not app.exception
    assert "WAIT · SNAPSHOT_MISSING" in [item.value for item in app.warning]
    assert "BACKTEST_MISSING" in app.info[-1].value
    assert [button.label for button in app.button] == ["Muat ulang laporan backtest"]
    assert not app.metric and not app.dataframe

    value = snapshot()
    write(live_path, value)
    monkeypatch.setenv("AURUM_DASHBOARD_BACKTEST", str(report_path))
    app.run()
    assert not app.exception
    assert "BUY" in [item.value for item in app.subheader]
    assert len(app.metric) == 4
    assert len(app.dataframe) == 2
    charts = app.get("vega_lite_chart") or app.get("arrow_vega_lite_chart")
    assert len(charts) == 2
    for chart in charts:
        spec = json.loads(chart.proto.spec)
        assert spec["encoding"]["x"]["scale"]["type"] == "utc"
    assert "***42" in " ".join(item.value for item in app.caption)
    assert "synthetic" not in " ".join(item.value for item in app.caption)

    value["observed_utc"] = NOW - 31
    write(live_path, value)
    report_path.write_text('{"status":', encoding="utf-8")
    app.run()
    assert not app.exception
    assert "WAIT · SNAPSHOT_STALE" in [item.value for item in app.warning]
    assert "BACKTEST_INVALID" in app.info[-1].value
    assert not app.metric and not app.dataframe


def test_dashboard_export_is_opt_in_and_strategy_tester_cannot_publish():
    ea = (ROOT / "mt5/Experts/Aurum_Expert_AI_XAUUSD.mq5").read_text(encoding="utf-8")
    assert "input bool InpDashboardSnapshot = false;" in ea
    assert "return InpDashboardSnapshot && !MQLInfoInteger(MQL_TESTER);" in ea
    assert ea.count("DashboardSnapshot.Publish(") == 2
    for path in (ROOT / "mt5/Presets").glob("*.set"):
        assert "InpDashboardSnapshot=false" in path.read_text(encoding="utf-8")
