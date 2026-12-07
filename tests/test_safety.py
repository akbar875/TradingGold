import ast
import re
from pathlib import Path

from aurum.config import load_config

ROOT = Path(__file__).resolve().parents[1]
PRESETS = ROOT / "mt5/Presets"


def test_python_has_no_order_or_position_mutation_calls():
    banned = {"order_send", "OrderSend", "OrderSendAsync"}
    for directory in ("python", "dashboard"):
        for path in (ROOT / directory).rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    name = getattr(node.func, "attr", getattr(node.func, "id", ""))
                    assert name not in banned, str(path)


def test_ea_only_submits_through_the_demo_adapters():
    adapters = {
        ROOT / "mt5/Include/Aurum/DemoExecution.mqh": ["CTrade", "PositionOpen"],
        ROOT / "mt5/Include/Aurum/PositionManagement.mqh": ["OrderSend"],
    }
    for path in (ROOT / "mt5").rglob("*"):
        if path.suffix in (".mq5", ".mqh"):
            text = path.read_text()
            assert not re.search(
                r"\b(OrderSendAsync|PositionModify|PositionClose|PositionClosePartial|"
                r"PositionCloseBy|OrderDelete)\b",
                text,
            ), path
            calls = re.findall(r"\b(?:CTrade|OrderSend|PositionOpen|Buy|Sell)\b", text)
            assert calls == adapters.get(path, []), path


def test_demo_entry_revalidates_market_and_ai_after_reservation_before_submit():
    source = (ROOT / "mt5/Experts/Aurum_Expert_AI_XAUUSD.mq5").read_text()
    entry = source.split("string TryDemoEntry", 1)[1].split("bool ManageChartPositions", 1)[0]
    final_check = entry.split("candidate.phase=EXEC_RESERVED;", 1)[1]
    before_submit = final_check.split("AurumSubmitDemoRequest(", 1)[0]
    assert before_submit.index("ReadEntryMarketSafety(") < before_submit.index(
        "AurumMarketEntryBlock("
    )
    assert (
        before_submit.index("AurumMarketEntryBlock(")
        < before_submit.index("ReadEntryAI(")
        < before_submit.index("AurumRecheckAI(")
        < before_submit.index("latest_ai.prediction.expiry_utc")
        < before_submit.index('if(final_block!="")')
    )
    cancellation = before_submit.split('if(final_block!="")', 1)[1]
    assert "candidate.phase=EXEC_SETTLED;" in cancellation
    assert "AurumAppendExecution(journal,candidate)" in cancellation
    assert "return final_block;" in cancellation


def test_presets_keep_auto_disabled():
    presets = sorted(PRESETS.glob("*.set"))
    required = {"Signal_Only.set", "Demo_Conservative.set"}
    assert required <= {path.name for path in presets}
    for path in presets:
        settings = {
            name: value.split("||", 1)[0].strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if not line.lstrip().startswith(";")
            for name, sep, value in (line.partition("="),)
            if sep
        }
        assert settings.get("InpEnableAutoTrade") == "false", path
        assert settings.get("InpSignalOnly") == "true", path
        assert settings.get("InpDemoOnly") == "true", path
        assert settings.get("InpLiveTradingConfirmation") == "", path
        assert settings.get("InpRequireNewsFilter") == "true", path
        assert settings.get("InpAIModelVersion") == "", path
        assert settings.get("InpAIModelExpiryUtc") == "0", path
        assert settings.get("InpTesterNewsFixture") == "false", path
        assert settings.get("InpExecutionDeviationPoints") == "0", path
        assert settings.get("InpProvisionDemoExecutionState") == "false", path
        assert settings.get("InpPartialTp") == "false", path


def test_shared_python_mql_defaults_match():
    config = load_config(ROOT / "config/default.yaml")
    mapping = {
        "InpSignalOnly": config.signal_only,
        "InpEnableAutoTrade": config.auto_trade,
        "InpDemoOnly": config.demo_only,
        "InpRequireAI": config.require_ai,
        "InpAISignalTtlSeconds": config.signal_ttl_seconds,
        "InpRequireLeverage2000": config.require_leverage_2000,
        "InpRequireNewsFilter": config.require_news_filter,
        "InpActiveSessionStartMinute": config.active_session_start_minute,
        "InpActiveSessionEndMinute": config.active_session_end_minute,
        "InpRolloverMinute": config.rollover_minute,
        "InpRolloverMinutesBefore": config.rollover_minutes_before,
        "InpRolloverMinutesAfter": config.rollover_minutes_after,
        "InpNewsMinutesBefore": config.news_minutes_before,
        "InpNewsMinutesAfter": config.news_minutes_after,
        "InpEmergencyKillSwitch": config.emergency_kill_switch,
        "InpMaxDailyLossPercent": config.max_daily_loss_percent,
        "InpMaxEntriesPerDay": config.max_entries_per_day,
        "InpMaxOpenPositionsPerSymbol": config.max_open_positions_per_symbol,
        "InpMaxConsecutiveLosses": config.max_consecutive_losses,
        "InpLossCooldownMinutes": config.loss_cooldown_minutes,
        "InpRiskMagic": config.risk_magic,
        "InpRiskPercentPerTrade": config.risk_percent_per_trade,
        "InpMaxLot": config.max_lot,
        "InpMaxMarginUseOfFreeMarginPercent": config.max_margin_use_percent,
        "InpPlanMinRR": config.min_planned_rr,
        "InpBreakEvenAtR": config.break_even_at_r,
        "InpTrailingStartR": config.trailing_start_r,
        "InpPartialTp": config.partial_tp,
    }
    source = (ROOT / "mt5/Experts/Aurum_Expert_AI_XAUUSD.mq5").read_text()
    assert config.live_trading_confirmation == ""
    assert 'input string InpLiveTradingConfirmation = "";' in source
    for name, value in mapping.items():
        literal = str(value).lower()
        assert re.search(rf"input \w+ {name} = {re.escape(literal)};", source)
        for path in (ROOT / "mt5/Presets").glob("*.set"):
            assert f"{name}={literal}" in path.read_text()


def test_ea_blocks_invalid_live_settings_and_non_demo_auto_before_signalling():
    source = (ROOT / "mt5/Experts/Aurum_Expert_AI_XAUUSD.mq5").read_text()
    init = source.split("int OnInit()", 1)[1].split("string SignalReasons(", 1)[0]
    validation = init.split("AurumExecutionSettingsBlock(", 1)[1].split(");", 1)[0]
    assert "InpDemoOnly" in validation and "InpLiveTradingConfirmation" in validation
    assert init.index("return INIT_PARAMETERS_INCORRECT;", init.index(validation)) < init.index(
        "EventSetTimer("
    )

    tick = source.split("void OnTick()", 1)[1]
    non_demo = tick.split("if(!InpSignalOnly && !AurumDemoAccount())", 1)[1]
    assert (
        non_demo.index('"WAIT | EXECUTION_DEMO_REQUIRED"')
        < non_demo.index("return;")
        < non_demo.index("Indicators.ReadLatest(")
    )


def test_strategy_settings_match_ea_defaults_in_both_presets():
    source = (ROOT / "mt5/Experts/Aurum_Expert_AI_XAUUSD.mq5").read_text()
    settings = dict(
        re.findall(
            r"^input (?:int|double) (Inp(?:EmaH[14]|Regime|Setup|Plan)\w+) = ([\d.]+);$",
            source,
            re.M,
        )
    )
    assert len(settings) == 18
    for path in PRESETS.glob("*.set"):
        for name, literal in settings.items():
            assert f"{name}={literal}" in path.read_text().splitlines(), path

    config = load_config(ROOT / "config/default.yaml")
    assert float(settings["InpSetupMaxStopAtr"]) == config.max_stop_distance_atr
