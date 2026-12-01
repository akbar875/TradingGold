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

enum {
    TRADE_RETCODE_REQUOTE = 10004, TRADE_RETCODE_REJECT = 10006,
    TRADE_RETCODE_PLACED = 10008, TRADE_RETCODE_DONE = 10009, TRADE_RETCODE_DONE_PARTIAL = 10010,
    TRADE_RETCODE_TIMEOUT = 10012, TRADE_RETCODE_INVALID = 10013,
    TRADE_RETCODE_INVALID_VOLUME = 10014, TRADE_RETCODE_INVALID_PRICE = 10015,
    TRADE_RETCODE_INVALID_STOPS = 10016, TRADE_RETCODE_TRADE_DISABLED = 10017,
    TRADE_RETCODE_MARKET_CLOSED = 10018, TRADE_RETCODE_NO_MONEY = 10019,
    TRADE_RETCODE_PRICE_CHANGED = 10020, TRADE_RETCODE_INVALID_FILL = 10030
};
enum {
    TRADE_ACTION_DEAL, MQL_TESTER, MQL_TRADE_ALLOWED, TERMINAL_CONNECTED, TERMINAL_TRADE_ALLOWED,
    ACCOUNT_LOGIN, ACCOUNT_SERVER, ACCOUNT_MARGIN_MODE, ACCOUNT_TRADE_MODE,
    ACCOUNT_TRADE_MODE_DEMO, ACCOUNT_TRADE_MODE_REAL, ACCOUNT_TRADE_MODE_CONTEST,
    ACCOUNT_MARGIN_MODE_RETAIL_HEDGING, ACCOUNT_MARGIN_MODE_RETAIL_NETTING, ACCOUNT_MARGIN_MODE_EXCHANGE,
    ACCOUNT_TRADE_ALLOWED, ACCOUNT_TRADE_EXPERT, ACCOUNT_EQUITY, ACCOUNT_MARGIN_FREE, ACCOUNT_LEVERAGE,
    SYMBOL_TRADE_EXEMODE, SYMBOL_FILLING_MODE, SYMBOL_ORDER_MODE, SYMBOL_TRADE_MODE,
    SYMBOL_TRADE_EXECUTION_REQUEST, SYMBOL_TRADE_EXECUTION_INSTANT,
    SYMBOL_TRADE_EXECUTION_MARKET, SYMBOL_TRADE_EXECUTION_EXCHANGE,
    SYMBOL_TRADE_MODE_FULL, SYMBOL_TRADE_MODE_LONGONLY, SYMBOL_TRADE_MODE_SHORTONLY,
    ORDER_TYPE, ORDER_MAGIC, ORDER_SYMBOL, ORDER_COMMENT, ORDER_TIME_SETUP, ORDER_STATE,
    ORDER_POSITION_ID, ORDER_VOLUME_INITIAL, ORDER_VOLUME_CURRENT, ORDER_SL, ORDER_TP,
    ORDER_STATE_FILLED, ORDER_STATE_CANCELED, ORDER_STATE_REJECTED, ORDER_STATE_EXPIRED,
    DEAL_ORDER, DEAL_MAGIC, DEAL_TYPE, DEAL_SYMBOL, DEAL_ENTRY, DEAL_VOLUME, DEAL_POSITION_ID,
    DEAL_TYPE_BUY, DEAL_TYPE_SELL, DEAL_ENTRY_IN, DEAL_ENTRY_OUT, DEAL_ENTRY_OUT_BY,
    POSITION_MAGIC, POSITION_SYMBOL, POSITION_IDENTIFIER, POSITION_SL, POSITION_TP
};
enum ENUM_ORDER_TYPE_FILLING { ORDER_FILLING_FOK, ORDER_FILLING_IOC };
constexpr int SYMBOL_FILLING_FOK = 1, SYMBOL_FILLING_IOC = 2;
constexpr int SYMBOL_ORDER_MARKET = 1, SYMBOL_ORDER_SL = 16, SYMBOL_ORDER_TP = 32;
constexpr int FILE_COMMON = 8;
constexpr int SEEK_END_MQL = 2;

struct MqlTradeRequest {
    int action = 0;
    string symbol;
    ulong magic = 0;
    ENUM_ORDER_TYPE type = ORDER_TYPE_BUY;
    double volume = 0, price = 0, sl = 0, tp = 0;
    ulong deviation = 0;
    ENUM_ORDER_TYPE_FILLING type_filling = ORDER_FILLING_FOK;
    string comment;
};
struct MqlTradeResult {
    uint retcode = 0;
    int retcode_external = 0;
    ulong order = 0, deal = 0;
    double volume = 0, price = 0;
};

struct BrokerRow {
    ulong ticket;
    std::map<int, long> numbers;
    std::map<int, double> amounts;
    std::map<int, string> texts;
};
struct JournalHandle {
    string path;
    std::size_t offset = 0;
};
struct DemoFixture {
    std::map<string, std::vector<char>> files;
    std::map<int, JournalHandle> handles;
    int next_handle = 1;
    bool fail_flush = false;
    bool fail_write = false;
    bool history_ok = true;
    bool connected = true;
    bool allowed = true;
    bool tester = false;
    long login = 100;
    long account_mode = ACCOUNT_TRADE_MODE_DEMO;
    long margin_mode = ACCOUNT_MARGIN_MODE_RETAIL_HEDGING;
    long execution = SYMBOL_TRADE_EXECUTION_MARKET;
    long filling = SYMBOL_FILLING_FOK | SYMBOL_FILLING_IOC;
    long order_modes = SYMBOL_ORDER_MARKET | SYMBOL_ORDER_SL | SYMBOL_ORDER_TP;
    long trade_mode = SYMBOL_TRADE_MODE_FULL;
    std::vector<BrokerRow> active_orders, orders, deals, positions;
    std::size_t selected_order = 0, selected_position = 0;
    int submissions = 0;
    MqlTradeResult response;
    MqlTradeRequest last_request;
} demo;

class CTrade {
    MqlTradeRequest request;
public:
    void SetAsyncMode(bool value) { assert(!value); }
    void SetExpertMagicNumber(ulong value) { request.magic = value; }
    void SetTypeFilling(ENUM_ORDER_TYPE_FILLING value) { request.type_filling = value; }
    void SetDeviationInPoints(ulong value) { request.deviation = value; }
    bool PositionOpen(const string &symbol, ENUM_ORDER_TYPE type, double volume, double price,
                      double sl, double tp, const string &comment) {
        request.symbol = symbol;
        request.type = type;
        request.volume = volume;
        request.price = price;
        request.sl = sl;
        request.tp = tp;
        request.comment = comment;
        demo.last_request = request;
        ++demo.submissions;
        return demo.response.retcode != TRADE_RETCODE_TIMEOUT;
    }
    void Result(MqlTradeResult &result) { result = demo.response; }
};

long AccountInfoInteger(int property) {
    switch (property) {
        case ACCOUNT_LOGIN: return demo.login;
        case ACCOUNT_MARGIN_MODE: return demo.margin_mode;
        case ACCOUNT_TRADE_MODE: return demo.account_mode;
        case ACCOUNT_TRADE_ALLOWED:
        case ACCOUNT_TRADE_EXPERT: return demo.allowed;
        case ACCOUNT_LEVERAGE: return 2000;
    }
    assert(false);
    return 0;
}
double AccountInfoDouble(int property) {
    assert(property == ACCOUNT_EQUITY || property == ACCOUNT_MARGIN_FREE);
    return 1000;
}
string AccountInfoString(int property) {
    assert(property == ACCOUNT_SERVER);
    return "Fixture-Demo";
}
bool MQLInfoInteger(int property) { return property == MQL_TESTER ? demo.tester : demo.allowed; }
bool TerminalInfoInteger(int property) { return property == TERMINAL_CONNECTED ? demo.connected : demo.allowed; }
bool SymbolInfoInteger(const string &, int property, long &value) {
    switch (property) {
        case SYMBOL_TRADE_EXEMODE: value = demo.execution; return true;
        case SYMBOL_FILLING_MODE: value = demo.filling; return true;
        case SYMBOL_ORDER_MODE: value = demo.order_modes; return true;
        case SYMBOL_TRADE_MODE: value = demo.trade_mode; return true;
    }
    return false;
}
bool SymbolInfoDouble(const string &symbol, int property, double &value) {
    value = SymbolInfoDouble(symbol, property);
    return true;
}
template<class... Args> void PrintFormat(const char *, Args...) {}
string StringSubstr(const string &value, int start, int count) { return value.substr(start, count); }

int FileOpen(const string &path, int flags) {
    assert(flags & FILE_COMMON);
    for (const auto &entry : demo.handles)
        if (entry.second.path == path) return INVALID_HANDLE;
    const int handle = demo.next_handle++;
    demo.handles.emplace(handle, JournalHandle{path});
    demo.files.try_emplace(path);
    return handle;
}
bool FileIsExist(const string &path, int) { return demo.files.count(path) != 0; }
ulong FileSize(int handle) { return demo.files.at(demo.handles.at(handle).path).size(); }
bool FileSeek(int handle, int offset, int origin) {
    auto &file = demo.handles.at(handle);
    file.offset = (origin == SEEK_END_MQL ? FileSize(handle) : 0) + offset;
    return true;
}
template<class T> uint FileReadStruct(int handle, T &value) {
    auto &file = demo.handles.at(handle);
    const auto &bytes = demo.files.at(file.path);
    if (file.offset + sizeof(T) > bytes.size()) return 0;
    std::memcpy(&value, bytes.data() + file.offset, sizeof(T));
    file.offset += sizeof(T);
    return sizeof(T);
}
template<class T> uint FileWriteStruct(int handle, const T &value) {
    if (demo.fail_write) return 0;
    auto &file = demo.handles.at(handle);
    auto &bytes = demo.files.at(file.path);
    bytes.resize(file.offset + sizeof(T));
    std::memcpy(bytes.data() + file.offset, &value, sizeof(T));
    file.offset += sizeof(T);
    return sizeof(T);
}
long FileReadLong(int handle) { long value = 0; FileReadStruct(handle, value); return value; }
uint FileWriteLong(int handle, long value) { return FileWriteStruct(handle, value); }
void FileClose(int handle) { assert(demo.handles.erase(handle) == 1); }
void FileFlush(int) { if (demo.fail_flush) claim_file.error = 1; }

int OrdersTotal() { return static_cast<int>(demo.active_orders.size()); }
int PositionsTotal() { return static_cast<int>(demo.positions.size()); }
int HistoryOrdersTotal() { return static_cast<int>(demo.orders.size()); }
int HistoryDealsTotal() { return static_cast<int>(demo.deals.size()); }
bool HistorySelect(datetime from, datetime to) { return demo.history_ok && from <= to; }
ulong OrderGetTicket(int index) { demo.selected_order = index; return demo.active_orders.at(index).ticket; }
ulong PositionGetTicket(int index) { demo.selected_position = index; return demo.positions.at(index).ticket; }
ulong HistoryOrderGetTicket(int index) { return demo.orders.at(index).ticket; }
ulong HistoryDealGetTicket(int index) { return demo.deals.at(index).ticket; }
long OrderGetInteger(int property) { return demo.active_orders.at(demo.selected_order).numbers.at(property); }
string OrderGetString(int property) { return demo.active_orders.at(demo.selected_order).texts.at(property); }
long PositionGetInteger(int property) { return demo.positions.at(demo.selected_position).numbers.at(property); }
double PositionGetDouble(int property) { return demo.positions.at(demo.selected_position).amounts.at(property); }
string PositionGetString(int property) { return demo.positions.at(demo.selected_position).texts.at(property); }
const BrokerRow &Record(const std::vector<BrokerRow> &rows, ulong ticket) {
    for (const auto &row : rows) if (row.ticket == ticket) return row;
    assert(false);
    return rows.front();
}
long HistoryOrderGetInteger(ulong ticket, int property) { return Record(demo.orders, ticket).numbers.at(property); }
double HistoryOrderGetDouble(ulong ticket, int property) { return Record(demo.orders, ticket).amounts.at(property); }
string HistoryOrderGetString(ulong ticket, int property) { return Record(demo.orders, ticket).texts.at(property); }
long HistoryDealGetInteger(ulong ticket, int property) { return Record(demo.deals, ticket).numbers.at(property); }
double HistoryDealGetDouble(ulong ticket, int property) { return Record(demo.deals, ticket).amounts.at(property); }
string HistoryDealGetString(ulong ticket, int property) { return Record(demo.deals, ticket).texts.at(property); }
bool HistoryDealGetInteger(ulong ticket, int property, long &value) {
    for (const auto &row : demo.deals)
        if (row.ticket == ticket) { value = row.numbers.at(property); return true; }
    return false;
}

#include <Aurum/DemoExecution.mqh>

static constexpr long magic = 260013;
static constexpr datetime execution_time = 1900;

AurumExecutionRecord Candidate(ulong key, const string &symbol, datetime bar = 900) {
    AurumExecutionRecord record{};
    record.signal = key;
    record.symbol = AurumSignalHash(symbol);
    record.bar = bar;
    record.quote_msc = execution_time * 1000;
    record.magic = magic;
    record.side = ORDER_TYPE_BUY;
    record.attempt = 1;
    record.phase = EXEC_RESERVED;
    return record;
}

void RequestAndDemoPermissions() {
    demo = {};
    MqlTick quote{execution_time, 1999.90, 2000.00, execution_time * 1000};
    AurumTradePlan plan{};
    plan.entry = quote.ask;
    plan.zone_low = 1999.60;
    plan.zone_high = 2000.05;
    plan.stop_loss = 1999;
    plan.take_profit = 2003;
    AurumPositionSize size{};
    size.volume = 0.01;
    MqlTradeRequest request{};
    const string account = AurumExecutionAccount();
    const string id = AurumExecutionSignalId(42);
    assert(AurumDemoRequest("XAUUSDm", ORDER_TYPE_BUY, magic, 2, quote, plan, size, id, request));
    assert(request.type_filling == ORDER_FILLING_FOK && request.sl == plan.stop_loss && request.tp == plan.take_profit);
    assert(!AurumDemoRequest("XAUUSDm", ORDER_TYPE_BUY, magic, 10, quote, plan, size, id, request));
    demo.filling = SYMBOL_FILLING_IOC;
    assert(AurumDemoRequest("XAUUSDm", ORDER_TYPE_BUY, magic, 2, quote, plan, size, id, request));
    assert(request.type_filling == ORDER_FILLING_IOC);
    demo.filling = 0;
    assert(!AurumDemoRequest("XAUUSDm", ORDER_TYPE_BUY, magic, 0, quote, plan, size, id, request));
    demo.execution = SYMBOL_TRADE_EXECUTION_INSTANT;
    plan.entry = quote.bid;
    plan.stop_loss = 2001;
    plan.take_profit = 1997;
    assert(AurumDemoRequest("XAUUSDm", ORDER_TYPE_SELL, magic, 2, quote, plan, size, id, request));
    assert(request.type == ORDER_TYPE_SELL && request.type_filling == ORDER_FILLING_FOK);
    demo.order_modes &= ~SYMBOL_ORDER_SL;
    assert(!AurumDemoRequest("XAUUSDm", ORDER_TYPE_SELL, magic, 0, quote, plan, size, id, request));

    MqlTradeResult result{};
    demo.account_mode = ACCOUNT_TRADE_MODE_REAL;
    assert(!AurumSubmitDemoRequest(account, request, result));
    demo.account_mode = ACCOUNT_TRADE_MODE_CONTEST;
    assert(!AurumSubmitDemoRequest(account, request, result));
    demo.account_mode = ACCOUNT_TRADE_MODE_DEMO;
    demo.tester = true;
    assert(!AurumSubmitDemoRequest(account, request, result));
    demo.tester = false;
    demo.allowed = false;
    assert(!AurumSubmitDemoRequest(account, request, result));
    demo.allowed = true;
    ++demo.login;
    assert(!AurumSubmitDemoRequest(account, request, result));
    --demo.login;
    assert(demo.submissions == 0);
    request.sl = 0;
    assert(!AurumSubmitDemoRequest(account, request, result));
    request.sl = plan.stop_loss;
    demo.response.retcode = TRADE_RETCODE_TIMEOUT;
    assert(AurumSubmitDemoRequest(account, request, result));
    assert(demo.submissions == 1 && result.retcode == TRADE_RETCODE_TIMEOUT);
    assert(demo.last_request.sl == plan.stop_loss && demo.last_request.tp == plan.take_profit &&
           demo.last_request.magic == magic && demo.last_request.deviation == 2 && demo.last_request.comment == id);
}

void JournalRestartAndLateFill() {
    demo = {};
    const string account = AurumExecutionAccount();
    auto candidate = Candidate(42, "XAUUSDm");
    auto other_chart = Candidate(43, "OTHER");
    AurumExecutionRecord latest{};
    AurumExecutionRecord symbol_fill{};
    bool seen = false;
    const int lock = FileOpen("anchor", FILE_COMMON);
    assert(AurumOpenExecutionJournal(lock, "journal", 123, account, "XAUUSDm", magic, execution_time, false)
           == INVALID_HANDLE);
    assert(!FileIsExist("journal", FILE_COMMON));
    const int journal = AurumOpenExecutionJournal(lock, "journal", 123, account, "XAUUSDm", magic, execution_time, true);
    assert(journal != INVALID_HANDLE);
    assert(AurumReadExecutions(journal, 123, candidate, latest, symbol_fill, seen) && !seen);
    assert(AurumExecutionAttempt(latest, candidate, seen) == 1);
    assert(AurumAppendExecution(journal, candidate));
    assert(FileOpen("anchor", FILE_COMMON) == INVALID_HANDLE);
    MqlTradeRequest request{};
    request.symbol = "XAUUSDm";
    request.magic = magic;
    request.type = ORDER_TYPE_BUY;
    request.volume = .04;
    request.price = 2000;
    request.sl = 1999;
    request.tp = 2004;
    request.comment = AurumExecutionSignalId(candidate.signal);
    demo.response.retcode = TRADE_RETCODE_TIMEOUT;
    MqlTradeResult response{};
    assert(AurumSubmitDemoRequest(account, request, response));
    assert(response.retcode == TRADE_RETCODE_TIMEOUT);
    // Simulate a crash before the broker response can be appended.
    FileClose(journal);
    FileClose(lock);

    const int restart_lock = FileOpen("anchor", FILE_COMMON);
    const int reopened = AurumOpenExecutionJournal(restart_lock, "journal", 123, account, "OTHER", magic, execution_time, false);
    assert(AurumReadExecutions(reopened, 123, other_chart, latest, symbol_fill, seen) && !seen);
    assert(AurumExecutionAttempt(latest, other_chart, seen) == 0);
    assert(AurumReconcileExecution(latest, execution_time + 1) == "EXECUTION_RECONCILE_PENDING");
    assert(AurumExecutionResponse(TRADE_RETCODE_TIMEOUT, 0, 0, 1) == EXEC_AWAITING);
    assert(AurumExecutionResponse(TRADE_RETCODE_DONE_PARTIAL, 50, 0, 1) == EXEC_AWAITING);
    assert(AurumExecutionResponse(TRADE_RETCODE_PLACED, 50, 0, 1) == EXEC_AWAITING);

    demo.orders.push_back({50, {{ORDER_MAGIC, magic}, {ORDER_TYPE, ORDER_TYPE_BUY}, {ORDER_TIME_SETUP, execution_time},
                                {ORDER_STATE, ORDER_STATE_CANCELED}, {ORDER_POSITION_ID, 52}},
                           {{ORDER_VOLUME_INITIAL, .04}, {ORDER_VOLUME_CURRENT, .02}, {ORDER_SL, 1999}, {ORDER_TP, 2004}},
                           {{ORDER_COMMENT, AurumExecutionSignalId(candidate.signal)}, {ORDER_SYMBOL, "XAUUSDm"}}});
    assert(AurumReconcileExecution(latest, execution_time + 2) == "EXECUTION_RECONCILE_PENDING");
    assert(!AurumExecutionRiskSeesFill(51));
    demo.deals.push_back({51, {{DEAL_ENTRY, DEAL_ENTRY_IN}, {DEAL_POSITION_ID, 52}, {DEAL_ORDER, 50},
                               {DEAL_MAGIC, magic}, {DEAL_TYPE, DEAL_TYPE_BUY}}, {{DEAL_VOLUME, .02}},
                          {{DEAL_SYMBOL, "XAUUSDm"}}});
    assert(AurumReconcileExecution(latest, execution_time + 2) == "EXECUTION_RECONCILE_PENDING");
    demo.positions.push_back({52, {{POSITION_IDENTIFIER, 52}, {POSITION_MAGIC, magic}},
                              {{POSITION_SL, 0}, {POSITION_TP, 2004}}, {{POSITION_SYMBOL, "XAUUSDm"}}});
    assert(AurumReconcileExecution(latest, execution_time + 2) == "EXECUTION_PROTECTION_MISSING");
    demo.deals[0].numbers[DEAL_MAGIC]++;
    assert(AurumReconcileExecution(latest, execution_time + 2) == "EXECUTION_OWNERSHIP_UNKNOWN");
    demo.deals[0].numbers[DEAL_MAGIC] = magic;
    demo.positions[0].amounts[POSITION_SL] = 1999;
    assert(AurumReconcileExecution(latest, execution_time + 2).empty());
    assert(latest.phase == EXEC_SETTLED && latest.order == 50 && latest.deal == 51);
    assert(AurumExecutionRiskSeesFill(latest.deal));
    assert(AurumAppendExecution(reopened, latest));

    auto different_setup_same_bar = Candidate(44, "XAUUSDm");
    assert(FileSeek(reopened, 0, SEEK_SET));
    assert(AurumReadExecutions(reopened, 123, different_setup_same_bar, latest, symbol_fill, seen) && seen);
    assert(symbol_fill.deal == 51);
    assert(AurumExecutionAttempt(latest, different_setup_same_bar, seen) == 0);
    assert(demo.submissions == 1);
    FileClose(reopened);
    demo.files.erase("journal");
    assert(FileSeek(restart_lock, 0, SEEK_SET));
    assert(AurumOpenExecutionJournal(restart_lock, "journal", 123, account, "XAUUSDm", magic, execution_time, true) == INVALID_HANDLE);
    FileClose(restart_lock);
    demo.files.erase("anchor");
    demo.positions.clear();
    const int missing_lock = FileOpen("anchor", FILE_COMMON);
    assert(AurumOpenExecutionJournal(missing_lock, "journal", 123, account, "XAUUSDm", magic,
                                     execution_time + 2, true) == INVALID_HANDLE);
    assert(!FileIsExist("journal", FILE_COMMON));
    FileClose(missing_lock);
}

void RetryAndCorruption() {
    demo = {};
    auto record = Candidate(42, "XAUUSDm");
    const int handle = FileOpen("journal", FILE_COMMON);
    assert(AurumWriteExecutionHeader(handle, 123));
    assert(AurumAppendExecution(handle, record));
    auto latest = record;
    latest.retcode = TRADE_RETCODE_REQUOTE;
    latest.phase = AurumExecutionResponse(latest.retcode, 0, 0, latest.attempt);
    assert(latest.phase == EXEC_RETRY && AurumAppendExecution(handle, latest));
    assert(AurumExecutionAttempt(latest, record, true) == 0);
    ++record.quote_msc;
    assert(AurumExecutionAttempt(latest, record, true) == 2);
    record.attempt = 2;
    assert(AurumAppendExecution(handle, record));
    record.retcode = TRADE_RETCODE_PRICE_CHANGED;
    record.phase = AurumExecutionResponse(record.retcode, 0, 0, 2);
    assert(record.phase == EXEC_SETTLED && AurumAppendExecution(handle, record));
    assert(AurumExecutionResponse(TRADE_RETCODE_INVALID_STOPS, 0, 0, 1) == EXEC_SETTLED);
    assert(AurumExecutionResponse(TRADE_RETCODE_REQUOTE, 50, 0, 1) == EXEC_AWAITING);
    bool seen = false;
    AurumExecutionRecord symbol_fill{};
    assert(FileSeek(handle, 0, SEEK_SET));
    assert(AurumReadExecutions(handle, 123, record, latest, symbol_fill, seen) && seen);
    assert(AurumExecutionAttempt(latest, record, seen) == 0);
    demo.files.at("journal").back() ^= 1;
    assert(FileSeek(handle, 0, SEEK_SET));
    assert(!AurumReadExecutions(handle, 123, record, latest, symbol_fill, seen));
    demo.fail_write = true;
    assert(!AurumAppendExecution(handle, record));
    demo.fail_write = false;
    demo.fail_flush = true;
    assert(!AurumAppendExecution(handle, record));
    FileClose(handle);
}

void ExposureOwnership() {
    demo = {};
    demo.margin_mode = ACCOUNT_MARGIN_MODE_RETAIL_NETTING;
    demo.active_orders.push_back({31, {{ORDER_MAGIC, magic + 1}}, {}, {{ORDER_SYMBOL, "XAUUSDm"}}});
    assert(AurumExecutionExposure("XAUUSDm", magic, false) == "EXECUTION_ACTIVE_ORDER");
    demo.margin_mode = ACCOUNT_MARGIN_MODE_RETAIL_HEDGING;
    assert(AurumExecutionExposure("XAUUSDm", magic, false).empty());
    demo.active_orders[0].numbers[ORDER_MAGIC] = magic;
    assert(AurumExecutionExposure("OTHER", magic, false) == "EXECUTION_ACTIVE_ORDER");
    demo.active_orders.clear();
    demo.positions.push_back({52, {{POSITION_IDENTIFIER, 52}, {POSITION_MAGIC, magic + 1}},
                              {{POSITION_SL, 0}, {POSITION_TP, 0}}, {{POSITION_SYMBOL, "XAUUSDm"}}});
    demo.margin_mode = ACCOUNT_MARGIN_MODE_RETAIL_NETTING;
    assert(AurumExecutionExposure("XAUUSDm", magic, false) == "EXECUTION_FOREIGN_NETTING_POSITION");
}

int main() {
    RequestAndDemoPermissions();
    JournalRestartAndLateFill();
    RetryAndCorruption();
    ExposureOwnership();
}
