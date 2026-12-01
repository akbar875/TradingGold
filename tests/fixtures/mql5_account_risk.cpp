#include <cstring>
#include <map>

#define main indicators_main
#define FileOpen ClaimFileOpen
#define FileSize ClaimFileSize
#define FileReadLong ClaimFileReadLong
#define FileWriteLong ClaimFileWriteLong
#define FileFlush ClaimFileFlush
#define FileClose ClaimFileClose
#include "mql5_indicators.cpp"
#undef FileOpen
#undef FileSize
#undef FileReadLong
#undef FileWriteLong
#undef FileFlush
#undef FileClose
#undef main

constexpr int FILE_COMMON = 8;
constexpr int RISK_HANDLE = 2;
enum {
    ACCOUNT_MARGIN_MODE, ACCOUNT_LOGIN, ACCOUNT_SERVER, ACCOUNT_EQUITY,
    MQL_TESTER, TERMINAL_CONNECTED, ACCOUNT_MARGIN_MODE_RETAIL_HEDGING,
    ACCOUNT_MARGIN_MODE_RETAIL_NETTING, ACCOUNT_MARGIN_MODE_EXCHANGE,
    DEAL_TYPE_BUY, DEAL_TYPE_SELL, DEAL_TYPE_BUY_CANCELED, DEAL_TYPE_SELL_CANCELED,
    DEAL_TYPE_BALANCE, DEAL_ENTRY_IN, DEAL_ENTRY_OUT, DEAL_ENTRY_OUT_BY, DEAL_ENTRY_INOUT,
    DEAL_TYPE, DEAL_TIME_MSC, DEAL_ENTRY, DEAL_MAGIC, DEAL_POSITION_ID,
    DEAL_ORDER, DEAL_VOLUME, DEAL_PROFIT, DEAL_COMMISSION, DEAL_SWAP, DEAL_FEE,
    POSITION_SYMBOL, POSITION_IDENTIFIER, POSITION_MAGIC, POSITION_VOLUME,
    POSITION_TYPE, POSITION_TYPE_BUY, POSITION_TYPE_SELL
};

struct RiskDeal {
    ulong ticket;
    long long time_msc;
    long type;
    long entry;
    long magic;
    long position;
    long order;
    double volume;
    double profit;
    double commission = 0;
    double swap = 0;
    double fee = 0;
};

struct RiskOpenPosition {
    ulong ticket;
    long id;
    long magic;
    double volume;
    long type = POSITION_TYPE_BUY;
    string symbol = "XAUUSDm";
};

struct RiskTerminal {
    std::vector<RiskDeal> deals;
    std::vector<RiskOpenPosition> positions;
    std::map<string, std::vector<char>> common;
    string opened;
    std::size_t offset = 0;
    long account = 89;
    long mode = ACCOUNT_MARGIN_MODE_RETAIL_HEDGING;
    datetime now = 172800 + 10;
    double equity = 1000;
    bool tester = false;
    bool connected = true;
    bool history_ok = true;
    bool metadata_ok = true;
    bool file_locked = false;
    bool fail_write = false;
    bool fail_flush = false;
    int selected = -1;
} terminal;

template<class T>
int ArrayResize(std::vector<T> &values, int count, int) {
    values.resize(count);
    return count;
}

bool ArraySort(std::vector<ulong> &values) {
    std::sort(values.begin(), values.end());
    return true;
}

int ArrayBsearch(const std::vector<ulong> &values, ulong key) {
    const auto match = std::lower_bound(values.begin(), values.end(), key);
    return match == values.end() ? static_cast<int>(values.size()) - 1
                                 : static_cast<int>(match - values.begin());
}

long AccountInfoInteger(int property) {
    if (property == ACCOUNT_LOGIN) return terminal.account;
    assert(property == ACCOUNT_MARGIN_MODE);
    return terminal.mode;
}

string AccountInfoString(int property) {
    assert(property == ACCOUNT_SERVER);
    return "Test-Broker";
}

double AccountInfoDouble(int property) {
    assert(property == ACCOUNT_EQUITY);
    return terminal.equity;
}

int MQLInfoInteger(int property) {
    assert(property == MQL_TESTER);
    return terminal.tester;
}

bool TerminalInfoInteger(int property) {
    assert(property == TERMINAL_CONNECTED);
    return terminal.connected;
}

datetime TimeCurrent() { return terminal.now; }

bool HistorySelect(datetime start, datetime end) {
    assert(start == 0 && end == terminal.now);
    return terminal.history_ok;
}
int HistoryDealsTotal() { return static_cast<int>(terminal.deals.size()); }
ulong HistoryDealGetTicket(int index) { return terminal.deals.at(index).ticket; }

const RiskDeal &find_deal(ulong ticket) {
    for (const auto &deal : terminal.deals)
        if (deal.ticket == ticket) return deal;
    std::abort();
}

bool HistoryDealGetInteger(ulong ticket, int property, long &output) {
    const auto &deal = find_deal(ticket);
    switch (property) {
        case DEAL_TYPE: output = deal.type; break;
        case DEAL_TIME_MSC: output = static_cast<long>(deal.time_msc); break;
        case DEAL_ENTRY: output = deal.entry; break;
        case DEAL_MAGIC: output = deal.magic; break;
        case DEAL_POSITION_ID: output = deal.position; break;
        case DEAL_ORDER: output = deal.order; break;
        default: std::abort();
    }
    return terminal.metadata_ok;
}

bool HistoryDealGetDouble(ulong ticket, int property, double &output) {
    const auto &deal = find_deal(ticket);
    switch (property) {
        case DEAL_VOLUME: output = deal.volume; break;
        case DEAL_PROFIT: output = deal.profit; break;
        case DEAL_COMMISSION: output = deal.commission; break;
        case DEAL_SWAP: output = deal.swap; break;
        case DEAL_FEE: output = deal.fee; break;
        default: std::abort();
    }
    return terminal.metadata_ok;
}

int PositionsTotal() { return static_cast<int>(terminal.positions.size()); }
ulong PositionGetTicket(int index) { return terminal.positions.at(index).ticket; }

bool PositionSelectByTicket(ulong ticket) {
    for (int index = 0; index < PositionsTotal(); ++index) {
        if (terminal.positions[index].ticket == ticket) {
            terminal.selected = index;
            return true;
        }
    }
    return false;
}

bool PositionGetString(int property, string &output) {
    assert(property == POSITION_SYMBOL);
    output = terminal.positions.at(terminal.selected).symbol;
    return terminal.metadata_ok;
}

bool PositionGetInteger(int property, long &output) {
    const auto &position = terminal.positions.at(terminal.selected);
    switch (property) {
        case POSITION_IDENTIFIER: output = position.id; break;
        case POSITION_MAGIC: output = position.magic; break;
        case POSITION_TYPE: output = position.type; break;
        default: std::abort();
    }
    return terminal.metadata_ok;
}

bool PositionGetDouble(int property, double &output) {
    assert(property == POSITION_VOLUME);
    output = terminal.positions.at(terminal.selected).volume;
    return terminal.metadata_ok;
}

bool FileIsExist(const string &path, int flags) {
    assert(flags == FILE_COMMON);
    return terminal.common.count(path) > 0;
}

template<class Number>
Number read_risk_file() {
    const auto &bytes = terminal.common.at(terminal.opened);
    if (terminal.offset + sizeof(Number) > bytes.size()) {
        claim_file.error = 1;
        return {};
    }
    Number result;
    std::memcpy(&result, bytes.data() + terminal.offset, sizeof(Number));
    terminal.offset += sizeof(Number);
    return result;
}

template<class Number>
uint write_risk_file(Number value) {
    auto &bytes = terminal.common.at(terminal.opened);
    if (terminal.fail_write) return 0;
    assert(terminal.offset == bytes.size());
    const auto *start = reinterpret_cast<const char *>(&value);
    bytes.insert(bytes.end(), start, start + sizeof(Number));
    terminal.offset += sizeof(Number);
    return sizeof(Number);
}

double FileReadDouble(int handle) {
    assert(handle == RISK_HANDLE);
    return read_risk_file<double>();
}

uint FileWriteDouble(int handle, double value) {
    assert(handle == RISK_HANDLE);
    return write_risk_file(value);
}

int FileOpen(const string &path, int flags) {
    assert(flags == (FILE_READ | FILE_WRITE | FILE_BIN | FILE_COMMON));
    if (terminal.file_locked || !terminal.opened.empty()) return INVALID_HANDLE;
    terminal.common.try_emplace(path);
    terminal.opened = path;
    terminal.offset = 0;
    return RISK_HANDLE;
}

ulong FileSize(int handle) {
    assert(handle == RISK_HANDLE);
    return terminal.common.at(terminal.opened).size();
}

long FileReadLong(int handle) {
    assert(handle == RISK_HANDLE);
    return read_risk_file<long>();
}

uint FileWriteLong(int handle, long value) {
    assert(handle == RISK_HANDLE);
    return write_risk_file(value);
}

void FileFlush(int handle) {
    assert(handle == RISK_HANDLE);
    claim_file.error = terminal.fail_flush ? 1 : 0;
}

void FileClose(int handle) {
    assert(handle == RISK_HANDLE);
    terminal.opened.clear();
}

string EnumToString(int status);

#include <Aurum/AccountRiskState.mqh>

string EnumToString(int status) {
    switch (status) {
        case DAILY_LOSS_LIMIT: return "DAILY_LOSS_LIMIT";
        case DAILY_ENTRY_LIMIT: return "DAILY_ENTRY_LIMIT";
        case POSITION_LIMIT: return "POSITION_LIMIT";
        case LOSS_COOLDOWN: return "LOSS_COOLDOWN";
        case KILL_SWITCH: return "KILL_SWITCH";
        default: return "RISK_OTHER";
    }
}

constexpr long MAGIC = 260013;
constexpr datetime DAY = 172800;
constexpr AurumRiskSettings SETTINGS{2, 3, 1, 3, 60, MAGIC};

static void add_fill(long position, long order, int time, int entry, int type,
                     long owner, double volume, double profit, double commission = 0,
                     double swap = 0, double fee = 0) {
    terminal.deals.push_back({terminal.deals.size() + 1, (DAY + time) * 1000,
                              type, entry, owner, position, order, volume, profit,
                              commission, swap, fee});
}

static void test_restart_rollover_and_state_failures() {
    terminal = {};
    AurumAccountRiskResult risk;
    AurumAccountRisk first{};
    first.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == RISK_ACCOUNT_READY && risk.history == RISK_ACCOUNT_READY);
    assert(terminal.common.size() == 1);
    terminal.equity = 980;
    auto &record = terminal.common.begin()->second;
    const auto initial_size = record.size();
    terminal.fail_write = true;
    first.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == RISK_BASELINE_UNAVAILABLE && record.size() == initial_size);
    terminal.fail_write = false;
    terminal.equity = 1100;
    first.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == DAILY_LOSS_LIMIT && record.size() > initial_size);
    AurumAccountRisk restart{};
    restart.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == DAILY_LOSS_LIMIT);
    restart.Read("XAUUSDm", SETTINGS, true, risk);
    assert(risk.daily == KILL_SWITCH);
    terminal.file_locked = true;
    restart.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == RISK_BASELINE_UNAVAILABLE);
    terminal.file_locked = false;
    auto changed = SETTINGS;
    changed.max_entries = 5;
    restart.Read("XAUUSDm", changed, false, risk);
    assert(risk.daily == RISK_BASELINE_UNAVAILABLE);
    record.push_back('x');
    restart.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == RISK_BASELINE_UNAVAILABLE);
    terminal.now = DAY + 86400 + 1;
    restart.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == RISK_ACCOUNT_READY && terminal.common.size() == 2);
    terminal.now = DAY + 10;
    restart.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.history == RISK_ACCOUNT_UNAVAILABLE);
}

static void test_bootstrap_does_not_invent_equity() {
    terminal = {};
    terminal.positions.push_back({42, 42, 0, .5});
    AurumAccountRiskResult risk;
    AurumAccountRisk mid_day{};
    mid_day.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == RISK_BASELINE_UNAVAILABLE && terminal.common.empty());
    terminal.now = DAY;
    AurumAccountRisk rollover{};
    rollover.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == RISK_ACCOUNT_READY);
    terminal = {};
    add_fill(0, 0, 1, DEAL_ENTRY_IN, DEAL_TYPE_BALANCE, 0, 0, 200);
    AurumAccountRisk cash_deposit{};
    cash_deposit.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == RISK_BASELINE_UNAVAILABLE && risk.history == RISK_CASH_FLOW);
    terminal = {};
    terminal.history_ok = false;
    AurumAccountRisk disconnected{};
    disconnected.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.history == RISK_HISTORY_UNAVAILABLE);
    terminal.history_ok = true;
    terminal.connected = false;
    disconnected.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.history == RISK_ACCOUNT_UNAVAILABLE);
    terminal.connected = true;
    terminal.tester = true;
    disconnected.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == RISK_ACCOUNT_READY && terminal.common.empty());
}

static void test_history_replays_entries_and_cooldown() {
    terminal = {};
    AurumAccountRiskResult risk;
    AurumAccountRisk before_trades{};
    before_trades.Read("XAUUSDm", SETTINGS, false, risk);
    add_fill(1, 100, -12, DEAL_ENTRY_IN, DEAL_TYPE_BUY, MAGIC, .1, 0, -2);
    add_fill(1, 100, -11, DEAL_ENTRY_IN, DEAL_TYPE_BUY, MAGIC, .2, 0, -2);
    add_fill(1, 101, -10, DEAL_ENTRY_OUT, DEAL_TYPE_SELL, 0, .1, 1);
    add_fill(1, 102, -9, DEAL_ENTRY_OUT, DEAL_TYPE_SELL, MAGIC, .2, 1, 0, -1);
    add_fill(2, 110, 1, DEAL_ENTRY_IN, DEAL_TYPE_SELL, MAGIC, .2, 0);
    add_fill(2, 110, 2, DEAL_ENTRY_IN, DEAL_TYPE_SELL, MAGIC, .1, 0);
    add_fill(2, 111, 3, DEAL_ENTRY_OUT, DEAL_TYPE_BUY, MAGIC, .3, -5);
    add_fill(3, 120, 4, DEAL_ENTRY_IN, DEAL_TYPE_BUY, MAGIC, .3, 0);
    add_fill(3, 121, 5, DEAL_ENTRY_OUT, DEAL_TYPE_SELL, MAGIC, .3, 0, 0, 0, -1);
    add_fill(4, 130, 6, DEAL_ENTRY_IN, DEAL_TYPE_BUY, MAGIC, .2, 0);
    add_fill(4, 131, 7, DEAL_ENTRY_OUT, DEAL_TYPE_SELL, 0, .1, -7);
    terminal.positions.push_back({42, 4, MAGIC, .1});
    before_trades.InvalidateHistory();
    before_trades.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.entries == DAILY_ENTRY_LIMIT && risk.positions == POSITION_LIMIT);
    assert(risk.cooldown == LOSS_COOLDOWN && risk.history == RISK_ACCOUNT_READY);

    AurumRiskHistory history;
    assert(AurumReadRiskHistory("XAUUSDm", SETTINGS, DAY, terminal.now, history));
    assert(history.entries_today == 3 && history.losses == 3 && history.cooldown_trigger == DAY + 5);
    AurumAccountRisk restart{};
    restart.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.entries == DAILY_ENTRY_LIMIT && risk.cooldown == LOSS_COOLDOWN);

    add_fill(4, 132, 11, DEAL_ENTRY_OUT, DEAL_TYPE_SELL, 0, .1, 8);
    terminal.positions.clear();
    terminal.now = DAY + 12;
    restart.InvalidateHistory();
    restart.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.cooldown == LOSS_COOLDOWN && risk.positions == RISK_ACCOUNT_READY);
    assert(AurumReadRiskHistory("XAUUSDm", SETTINGS, DAY, terminal.now, history));
    assert(history.losses == 0 && history.cooldown_trigger == DAY + 5);
    terminal.now = DAY + 3604;
    restart.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.cooldown == LOSS_COOLDOWN);
    terminal.now = DAY + 3605;
    restart.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.cooldown == RISK_ACCOUNT_READY);

    terminal.deals.clear();
    AurumAccountRisk truncated{};
    truncated.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.history == RISK_HISTORY_UNAVAILABLE);
    terminal.now = DAY + 86400 + 1;
    truncated.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.daily == RISK_ACCOUNT_READY && risk.entries == RISK_ACCOUNT_READY);
}

static void test_account_position_ownership() {
    terminal = {};
    terminal.mode = ACCOUNT_MARGIN_MODE_RETAIL_NETTING;
    terminal.positions.push_back({42, 42, 0, .2});
    AurumRiskHistory history;
    assert(AurumReadRiskHistory("XAUUSDm", SETTINGS, DAY, terminal.now, history));
    assert(history.ownership_ambiguous);
    terminal.mode = ACCOUNT_MARGIN_MODE_RETAIL_HEDGING;
    assert(AurumReadRiskHistory("XAUUSDm", SETTINGS, DAY, terminal.now, history));
    assert(!history.ownership_ambiguous && history.open_on_symbol == 0);
    terminal.positions.clear();
    add_fill(1, 100, 1, DEAL_ENTRY_IN, DEAL_TYPE_BUY, 0, .1, 0);
    add_fill(1, 101, 2, DEAL_ENTRY_IN, DEAL_TYPE_BUY, MAGIC, .1, 0);
    add_fill(1, 102, 3, DEAL_ENTRY_OUT_BY, DEAL_TYPE_SELL, 0, .2, -1);
    assert(AurumReadRiskHistory("XAUUSDm", SETTINGS, DAY, terminal.now, history));
    assert(history.ownership_ambiguous);
    terminal.deals.clear();
    add_fill(1, 100, 1, DEAL_ENTRY_IN, DEAL_TYPE_BUY, MAGIC, .1, 0);
    add_fill(1, 101, 2, DEAL_ENTRY_INOUT, DEAL_TYPE_SELL, 0, .2, -1);
    terminal.positions.push_back({42, 1, 0, .1, POSITION_TYPE_SELL});
    AurumAccountRisk rollback{};
    AurumAccountRiskResult risk;
    rollback.Read("XAUUSDm", SETTINGS, false, risk);
    assert(risk.history == RISK_HISTORY_UNAVAILABLE ||
           risk.positions == POSITION_OWNERSHIP_AMBIGUOUS);
    terminal.metadata_ok = false;
    assert(!AurumReadRiskHistory("XAUUSDm", SETTINGS, DAY, terminal.now, history));
}

static void test_reason_order() {
    AurumAccountRiskResult risk{};
    risk.daily = DAILY_LOSS_LIMIT;
    risk.entries = DAILY_ENTRY_LIMIT;
    risk.positions = POSITION_LIMIT;
    risk.cooldown = LOSS_COOLDOWN;
    AurumSignalResult signal{};
    AurumAddSignalReason(signal, "NEWS_UNKNOWN");
    AurumAddSignalReason(signal, "AI_UNAVAILABLE");
    AurumAddAccountRiskBlocks(risk, signal);
    assert(signal.reason_count == 6);
    assert(signal.reasons[0] == "NEWS_UNKNOWN");
    assert(signal.reasons[1] == "AI_UNAVAILABLE");
    assert(signal.reasons[2] == "DAILY_LOSS_LIMIT");
    assert(signal.reasons[5] == "LOSS_COOLDOWN");
}

int main() {
    test_restart_rollover_and_state_failures();
    test_bootstrap_does_not_invent_equity();
    test_history_replays_entries_and_cooldown();
    test_account_position_ownership();
    test_reason_order();
}
