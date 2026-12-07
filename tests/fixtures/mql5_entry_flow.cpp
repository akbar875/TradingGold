// Exercise the EA's entry functions with a synthetic terminal and broker.
#define AURUM_ENTRY_FLOW_FIXTURE
#include "mql5_demo_execution.cpp"

#include <Aurum/AccountRisk.mqh>

const string _Symbol = "XAUUSDm";
AurumRegimeSettings RegimeSettings = regime_defaults;
AurumSetupSettings SetupSettings = setup_defaults;
AurumPlanSettings PlanSettings{0.20, 2.0, 0.0, 30};
AurumSizingSettings SizingSettings{0.25, 0.05, 15, true};
AurumRiskSettings RiskSettings{2, 3, 1, 2, 30, magic};
constexpr long InpRiskMagic = magic;
constexpr int InpExecutionDeviationPoints = 0;
constexpr bool InpRequireNewsFilter = true, InpRequireAI = true, InpDemoOnly = true;
bool InpSignalOnly, InpEnableAutoTrade, InpEmergencyKillSwitch;
string ExecutionStatus, PositionStatus, LastSubmittedSignal, LastAuditRejection;
datetime LastExecutionCheck;

struct AurumAIReading {
    string status = "BRIDGE_VALID";
    struct {
        string action = "BUY";
        datetime expiry_utc = 38730;
    } prediction;
    long utc_offset = 0;
};

struct EntryInputs {
    SetupFixture setup{false};
    AurumNewsStatus news = AURUM_NEWS_CLEAR;
    string ai_status = "BRIDGE_VALID";
    AurumDailyRisk daily{1000, false};
    int risk_reads = 0;
    bool risk_cache_invalidated = false;
    void (*after_reserve)() = nullptr;
} entry;

const struct {
    AurumIndicatorStatus ReadLatest(AurumIndicatorSnapshot &snapshot) const {
        snapshot = entry.setup.snapshot;
        return INDICATORS_READY;
    }
} Indicators;

const struct {
    void InvalidateHistory() const { entry.risk_cache_invalidated = true; }
    void Read(const string &, const AurumRiskSettings &settings, bool kill, AurumAccountRiskResult &result) const {
        assert(entry.risk_cache_invalidated);
        entry.risk_cache_invalidated = false;
        ++entry.risk_reads;
        result = {};
        result.daily = kill ? KILL_SWITCH : AurumEvaluateDailyRisk(demo.equity, settings.max_daily_loss_percent, entry.daily);
    }
} AccountRisk;

string EnumToString(AurumRiskStatus status) {
    assert(status == DAILY_LOSS_LIMIT || status == KILL_SWITCH || status == RISK_BASELINE_UNAVAILABLE);
    if (status == DAILY_LOSS_LIMIT) return "DAILY_LOSS_LIMIT";
    return status == KILL_SWITCH ? "KILL_SWITCH" : "RISK_BASELINE_UNAVAILABLE";
}

string EnumToString(AurumSizingStatus status) {
    switch (status) {
        case RISK_TOO_HIGH: return "RISK_TOO_HIGH";
        case INSUFFICIENT_MARGIN: return "INSUFFICIENT_MARGIN";
        case MARGIN_CALC_FAILED: return "MARGIN_CALC_FAILED";
        case LEVERAGE_MISMATCH: return "LEVERAGE_MISMATCH";
        default: assert(false); return "";
    }
}

string EnumToString(AurumPlanStatus status) {
    return status == BROKER_STOP_INVALID ? "BROKER_STOP_INVALID" : std::to_string(status);
}

AurumIndicatorStatus ReadSetup(const AurumIndicatorSnapshot &snapshot, const AurumRegimeResult &regime,
                               AurumSetupHistory &history, const MqlTick &quote, AurumSetupResult &result) {
    history = entry.setup.history;
    AurumEvaluateSetup(snapshot, regime, history, SetupSettings, quote, result);
    return INDICATORS_READY;
}

datetime ReadEntryMarketSafety(const string &, bool, const AurumIndicatorSnapshot &snapshot,
                               const MqlTick &quote, AurumMarketSafety &market) {
    const datetime now = TimeTradeServer();
    market = {AurumEntrySpreadReason(quote.bid, quote.ask, snapshot.prior_atr_mean, 0.25, quote.time, now, 30),
              "", entry.news};
    return now;
}

void ReadEntryAI(const string &, bool, const AurumIndicatorSnapshot &, const MqlTick &, AurumAIReading &ai) {
    ai.status = entry.ai_status;
}

void RecordEntryAudit(const string &, const AurumExecutionRecord &, const string &reason,
                      const string &, const string & = "", uint = 0) {
    if (reason == "EXECUTION_RESERVED" && entry.after_reserve)
        entry.after_reserve();
}

struct AurumAuditEvent { string signal; };
void AurumAuditInit(AurumAuditEvent &, const string &, const string &, const string &, const string &) {}
bool AurumAuditWriteChecked(const AurumAuditEvent &, const string &, const string &) { return true; }
void RecordExecutionAlert(const string &) {}
bool ManageChartPositions(int, int, long, const string &, bool) { return true; }
datetime TimeGMT() { return TimeTradeServer(); }
int StringFind(const string &value, const string &needle) {
    const auto index = value.find(needle);
    return index == string::npos ? -1 : static_cast<int>(index);
}

#include "entry_flow.hpp"

struct EntryFlow {
    string scope;
    AurumSignalResult eligible{};

    EntryFlow() {
        demo = {};
        entry = {};
        fixture = {};
        claim_file = {};
        sizing_terminal = {};
        ResetChart();
        InpSignalOnly = true;
        InpEnableAutoTrade = false;
        InpEmergencyKillSwitch = false;
        SetSignalIndicators(entry.setup.snapshot, SETUP_BUY);
        fixture.m15 = {entry.setup.snapshot.decision_time};
        demo.quote = entry.setup.tick;
        demo.quote.time_msc = demo.quote.time * 1000;
        demo.tick_size = 0.025;
        scope = AurumSignalScope(demo.login, AccountInfoString(ACCOUNT_SERVER), _Symbol);
        AurumEvaluateSignal(INDICATORS_READY, entry.setup.snapshot, RegimeSettings, entry.setup.regime,
                            INDICATORS_READY, entry.setup.Evaluate(), scope, true, eligible, AURUM_NEWS_CLEAR);
        assert(AurumDecisionAction(eligible, true, true) == "BUY");

        // Provision the same journal the EA opens on subsequent ticks.
        const string anchor = "Aurum_execution_v1_" + AurumSignalDigest(AurumExecutionAccount()) + ".lock";
        FileClose(FileOpen(anchor, FILE_READ | FILE_WRITE | FILE_BIN | FILE_COMMON));
        assert(RunDemoExecution(scope, eligible, false, true) == "EXECUTION_STATE_READY");
    }

    void EnableDemo() {
        InpSignalOnly = false;
        InpEnableAutoTrade = true;
    }

    void ResetChart() {
        LastExecutionCheck = 0;
        ExecutionStatus.clear();
        LastSubmittedSignal.clear();
        LastAuditRejection.clear();
    }

    void ExpectBlock(const string &reason, int expected_checks) {
        CheckDemoTick(scope, eligible, true);
        if (ExecutionStatus != reason)
            std::fprintf(stderr, "Expected %s, received %s (checks=%d, submissions=%d)\n",
                         reason.c_str(), ExecutionStatus.c_str(), demo.checks, demo.submissions);
        assert(ExecutionStatus == reason);
        assert(demo.checks == expected_checks && demo.submissions == 0 && LastSubmittedSignal.empty());
    }
};

void CheckAutoOffAndRestart() {
    EntryFlow flow;
    AurumTradePlan plan{};
    AurumPositionSize size{};
    assert(ReadTradePlan(entry.setup.snapshot, flow.eligible, entry.setup.history, demo.quote, plan) == PLAN_VALID);
    assert(ReadPositionSize(flow.eligible, plan, size) == SIZING_VALID);
    CheckDemoTick(flow.scope, flow.eligible, true);
    assert(demo.checks == 0 && demo.submissions == 0);
    assert(AurumDecisionAction(flow.eligible, true, true) == "BUY");

    flow.EnableDemo();
    demo.response.retcode = TRADE_RETCODE_TIMEOUT;
    CheckDemoTick(flow.scope, flow.eligible, true);
    assert(ExecutionStatus == "EXECUTION_RECONCILE_PENDING" && demo.checks == 1 && demo.submissions == 1);
    assert(demo.last_request.sl == plan.stop_loss && demo.last_request.tp == plan.take_profit);
    flow.ResetChart();
    ++demo.quote.time;
    demo.quote.time_msc = demo.quote.time * 1000;
    CheckDemoTick(flow.scope, flow.eligible, true);
    assert(ExecutionStatus == "EXECUTION_RECONCILE_PENDING" && demo.checks == 1 && demo.submissions == 1);
}

void CheckEntryRejections() {
    struct Case { const char *reason; int checks; void (*arrange)(); };
    for (const auto &test : {
        Case{"RISK_TOO_HIGH", 0, [] { demo.min_volume = 0.05; }},
        Case{"INSUFFICIENT_MARGIN", 0, [] { demo.free_margin = 1; }},
        Case{"MARGIN_CALC_FAILED", 0, [] { sizing_terminal.margin_ok = false; }},
        Case{"LEVERAGE_MISMATCH", 0, [] { demo.leverage = 500; }},
        Case{"RISK_BASELINE_UNAVAILABLE", 0, [] { demo.equity = std::numeric_limits<double>::quiet_NaN(); }},
        Case{"REGIME_SPREAD_TOO_WIDE", 0, [] { demo.quote.ask += 0.25; }},
        Case{"NEWS_UNKNOWN", 0, [] { entry.news = AURUM_NEWS_UNKNOWN; }},
        Case{"BRIDGE_STALE", 0, [] { entry.ai_status = "BRIDGE_STALE"; }},
        Case{"DAILY_LOSS_LIMIT", 0, [] { demo.equity = 980; }},
        Case{"EXECUTION_CHECK_REJECTED", 1, [] { demo.check_retcode = TRADE_RETCODE_NO_MONEY; }},
        Case{"EXECUTION_CONTEXT_CHANGED", 1, [] { demo.change_on_check = true; }},
        Case{"EXECUTION_STATE_UNAVAILABLE", 1, [] { demo.fail_write = true; }},
        Case{"BROKER_STOP_INVALID", 0, [] { demo.freeze = 500; }},
        Case{"EXECUTION_DEMO_REQUIRED", 0, [] { demo.account_mode = ACCOUNT_TRADE_MODE_REAL; }},
        Case{"EXECUTION_DEMO_REQUIRED", 0, [] { demo.connected = false; }},
        Case{"EXECUTION_FOREIGN_NETTING_POSITION", 0, [] {
            demo.margin_mode = ACCOUNT_MARGIN_MODE_RETAIL_NETTING;
            demo.positions.push_back({52, {{POSITION_MAGIC, 0}}, {}, {{POSITION_SYMBOL, _Symbol}}});
        }},
    }) {
        EntryFlow flow;
        flow.EnableDemo();
        test.arrange();
        flow.ExpectBlock(test.reason, test.checks);
    }
}

void CheckPostReservationRejections() {
    for (const auto &test : {
        std::pair<const char *, void (*)()>{"NEWS_UNKNOWN", [] { entry.news = AURUM_NEWS_UNKNOWN; }},
        {"BRIDGE_STALE", [] { entry.ai_status = "BRIDGE_STALE"; }},
        {"DAILY_LOSS_LIMIT", [] { demo.equity = 980; }},
        {"EXECUTION_BUDGET_CHANGED", [] { demo.free_margin = 1; }},
        {"KILL_SWITCH", [] { InpEmergencyKillSwitch = true; }},
    }) {
        EntryFlow flow;
        flow.EnableDemo();
        entry.after_reserve = test.second;
        flow.ExpectBlock(test.first, 1);
        if (string(test.first) == "DAILY_LOSS_LIMIT")
            assert(entry.daily.locked && entry.risk_reads == 2);

        // Read the persisted cancellation again after clearing the chart's volatile state.
        InpEmergencyKillSwitch = false;
        flow.ResetChart();
        flow.ExpectBlock("EXECUTION_DUPLICATE_SIGNAL", 1);
    }
}

int main() {
    CheckAutoOffAndRestart();
    {
        EntryFlow flow;
        flow.EnableDemo();
        InpEmergencyKillSwitch = true;
        CheckDemoTick(flow.scope, flow.eligible, true);
        assert(demo.checks == 0 && demo.submissions == 0 && LastSubmittedSignal.empty());
    }
    CheckEntryRejections();
    CheckPostReservationRejections();
}
