#define main indicators_main
#include "mql5_indicators.cpp"
#undef main

enum ENUM_DAY_OF_WEEK { SUNDAY, MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, SATURDAY };
enum { ERR_MARKET_SESSION_INDEX = 4307, TERMINAL_CONNECTED };
enum { CALENDAR_IMPORTANCE_NONE, CALENDAR_IMPORTANCE_LOW, CALENDAR_IMPORTANCE_MODERATE,
       CALENDAR_IMPORTANCE_HIGH };
enum { CALENDAR_TIMEMODE_DATETIME, CALENDAR_TIMEMODE_TENTATIVE };

struct MqlCalendarValue {
    datetime time;
    ulong event_id;
};

struct MqlCalendarEvent {
    ulong id;
    int importance;
    int time_mode;
};

struct MarketTerminal {
    std::array<std::vector<std::pair<datetime, datetime>>, 7> sessions;
    int session_error = 0;
    datetime now = 1736865000;
    ulong stamp = 1000;
    bool connected = true;
    int calendar_error = 0;
    int calendar_calls = 0;
    int catalog_count = 1;
    datetime from = 0;
    datetime until = 0;
    std::vector<MqlCalendarValue> values;
    std::vector<MqlCalendarEvent> events;
} market_terminal;

bool SymbolInfoSessionTrade(const string &symbol, ENUM_DAY_OF_WEEK day, uint index,
                            datetime &start, datetime &end) {
    assert(symbol == "XAUUSDm");
    if (market_terminal.session_error != 0 || index >= market_terminal.sessions[day].size()) {
        claim_file.error = market_terminal.session_error != 0
                           ? market_terminal.session_error : ERR_MARKET_SESSION_INDEX;
        return false;
    }
    std::tie(start, end) = market_terminal.sessions[day][index];
    return true;
}

bool TerminalInfoInteger(int property) {
    assert(property == TERMINAL_CONNECTED);
    return market_terminal.connected;
}

datetime TimeTradeServer() { return market_terminal.now; }
ulong GetTickCount64() { return market_terminal.stamp; }

template <typename T>
int ArraySize(const std::vector<T> &values) { return static_cast<int>(values.size()); }

template <typename T>
int ArrayResize(std::vector<T> &values, int size) {
    values.resize(size);
    return size;
}

int CalendarValueHistory(std::vector<MqlCalendarValue> &values, datetime from, datetime until,
                         const char *country, const string &currency) {
    assert(country == nullptr && currency == "USD");
    ++market_terminal.calendar_calls;
    market_terminal.from = from;
    market_terminal.until = until;
    values = market_terminal.values;
    claim_file.error = market_terminal.calendar_error;
    return ArraySize(values);
}

int CalendarEventByCurrency(const string &currency, std::vector<MqlCalendarEvent> &events) {
    assert(currency == "USD");
    events.resize(market_terminal.catalog_count);
    return market_terminal.catalog_count;
}

bool CalendarEventById(ulong id, MqlCalendarEvent &out) {
    for (auto event : market_terminal.events) {
        if (event.id == id) {
            out = event;
            return true;
        }
    }
    return false;
}

#include "Aurum/MarketSafetyTerminal.mqh"

void CheckEntryMarketSafety() {
    const AurumMarketSettings defaults{0, 1440, 0, 15, 15, 30, 15};
    assert(AurumValidMarketSettings(defaults));
    assert(AurumEntrySessionReason(defaults, 899) == "ROLLOVER_BLOCK");
    assert(AurumEntrySessionReason(defaults, 900).empty());
    assert(AurumEntrySessionReason(defaults, 85499).empty());
    assert(AurumEntrySessionReason(defaults, 85500) == "ROLLOVER_BLOCK");
    auto settings = defaults;
    settings.rollover_minute = 17 * 60;
    assert(AurumEntrySessionReason(settings, 16 * 3600 + 45 * 60) == "ROLLOVER_BLOCK");
    assert(AurumEntrySessionReason(settings, 17 * 3600 + 15 * 60).empty());
    settings = defaults;
    settings.session_start = 22 * 60;
    settings.session_end = 4 * 60;
    assert(AurumEntrySessionReason(settings, 22 * 3600).empty());
    assert(AurumEntrySessionReason(settings, 4 * 3600 - 1).empty());
    assert(AurumEntrySessionReason(settings, 4 * 3600) == "SESSION_INACTIVE");
    settings.session_end = settings.session_start;
    assert(AurumEntrySessionReason(settings, 22 * 3600) == "SESSION_UNKNOWN");

    // Broker weekday fixtures cover split sessions, a prior-day tail, and DST-visible wall times.
    market_terminal = {};
    market_terminal.sessions[SUNDAY] = {{22 * 3600, 25 * 3600}};
    market_terminal.sessions[MONDAY] = {{3600, 10 * 3600}, {11 * 3600, 86400}};
    auto session = [](int weekday, int second) { return AurumBrokerSessionReason("XAUUSDm", weekday, second); };
    assert(session(MONDAY, 1800).empty());
    assert(session(MONDAY, 10 * 3600) == "SESSION_CLOSED");
    assert(session(MONDAY, 11 * 3600).empty());
    assert(session(TUESDAY, 0) == "SESSION_CLOSED");
    assert(session(SATURDAY, 12 * 3600) == "SESSION_CLOSED");
    // A changed broker schedule is read anew, with no local offset to carry across days.
    market_terminal.sessions[MONDAY] = {{12 * 3600, 86400}};
    assert(session(MONDAY, 11 * 3600) == "SESSION_CLOSED");
    market_terminal.sessions[MONDAY].push_back({7200, 7200});
    assert(session(MONDAY, 12 * 3600) == "SESSION_UNKNOWN");
    market_terminal.session_error = 4302;
    assert(session(TUESDAY, 0) == "SESSION_UNKNOWN");

    auto spread = [](double bid, double ask, double atr, datetime quote_time, datetime now) {
        return AurumEntrySpreadReason(bid, ask, atr, 0.25, quote_time, now, 30);
    };
    assert(spread(2000, 2000.49, 2, 100, 129).empty());
    assert(spread(2000, 2000.50, 2, 100, 129) == "REGIME_SPREAD_TOO_WIDE");
    assert(spread(2000, 2000.49, 2, 100, 130) == "SPREAD_QUOTE_INVALID");
    assert(spread(2000, 2000.49, 2, 100, 99) == "SPREAD_QUOTE_INVALID");
    assert(spread(2000, 2000, 2, 100, 100) == "SPREAD_QUOTE_INVALID");
    assert(spread(2000, std::numeric_limits<double>::infinity(), 2, 100, 100) == "SPREAD_QUOTE_INVALID");
    assert(spread(2000, 2000.49, 0, 100, 100) == "SPREAD_QUOTE_INVALID");

    const datetime event = 1736865000;
    auto replay = [&](datetime now) { return AurumReplayTesterNews(true, now, defaults); };
    assert(AurumReplayTesterNews(false, event, defaults) == AURUM_NEWS_UNKNOWN);
    assert(replay(1736812800 + 899) == AURUM_NEWS_UNKNOWN);
    assert(replay(1736812800 + 900) == AURUM_NEWS_CLEAR);
    assert(replay(1736985600 - 1800) == AURUM_NEWS_UNKNOWN);
    assert(replay(event - 1801) == AURUM_NEWS_CLEAR);
    assert(replay(event - 1800) == AURUM_NEWS_BLOCKED);
    AurumMarketSafety market{"", "", replay(event - 1801)};
    assert(AurumMarketEntryBlock(market, true).empty());
    market.news = replay(event - 1800); // Clock advanced to a blocked window after reservation.
    assert(AurumMarketEntryBlock(market, true) == "NEWS_BLOCK");
    market.news = AURUM_NEWS_UNKNOWN;
    assert(AurumMarketEntryBlock(market, true) == "NEWS_UNKNOWN");
    assert(replay(event + 900) == AURUM_NEWS_BLOCKED);
    assert(replay(event + 901) == AURUM_NEWS_CLEAR);
    assert(replay(event + 86400) == AURUM_NEWS_CLEAR);
    settings = defaults;
    settings.news_before = 60;
    assert(AurumReplayTesterNews(true, event - 2701, settings) == AURUM_NEWS_CLEAR);
    assert(AurumReplayTesterNews(true, event - 2700, settings) == AURUM_NEWS_BLOCKED);
}

void CheckTerminalCalendar() {
    const AurumMarketSettings settings{0, 1440, 0, 15, 15, 30, 15};
    market_terminal = {};
    const datetime event_time = market_terminal.now;
    const string scope = "server/account/symbol";
    AurumTerminalCalendar calendar;
    auto refresh = [&] { calendar.Refresh(scope, market_terminal.now, settings); };
    auto read = [&] { return calendar.Read(scope, market_terminal.now, settings); };
    assert(read() == AURUM_NEWS_UNKNOWN);
    market_terminal.values = {{event_time, 42}};
    market_terminal.events = {{42, CALENDAR_IMPORTANCE_HIGH, CALENDAR_TIMEMODE_DATETIME}};
    refresh();
    refresh();
    assert(market_terminal.calendar_calls == 1 && read() == AURUM_NEWS_BLOCKED);
    assert(market_terminal.from % 86400 == 0 && market_terminal.until % 86400 == 0);
    assert(calendar.Read("other-account", event_time, settings) == AURUM_NEWS_UNKNOWN);
    market_terminal.now += 3600;
    assert(read() == AURUM_NEWS_UNKNOWN);
    refresh();
    assert(market_terminal.calendar_calls == 2 && read() == AURUM_NEWS_CLEAR);
    market_terminal.now += 61;
    market_terminal.stamp += 61000;
    assert(read() == AURUM_NEWS_UNKNOWN);
    market_terminal.calendar_error = 5400; // A partial result must invalidate the prior snapshot.
    refresh();
    assert(read() == AURUM_NEWS_UNKNOWN);
    market_terminal.calendar_error = 5401; // Timeout.
    market_terminal.stamp += 30000;
    refresh();
    assert(read() == AURUM_NEWS_UNKNOWN);
    calendar.Invalidate();
    market_terminal.calendar_error = 0;
    market_terminal.events.clear();
    refresh();
    assert(read() == AURUM_NEWS_UNKNOWN);
    calendar.Invalidate();
    market_terminal.events = {{42, CALENDAR_IMPORTANCE_HIGH, CALENDAR_TIMEMODE_TENTATIVE}};
    refresh();
    assert(read() == AURUM_NEWS_UNKNOWN);
    calendar.Invalidate();
    market_terminal.values.clear();
    market_terminal.catalog_count = 0;
    refresh();
    assert(read() == AURUM_NEWS_UNKNOWN);
    calendar.Invalidate();
    market_terminal.catalog_count = 1;
    refresh();
    assert(read() == AURUM_NEWS_CLEAR);
    market_terminal.connected = false;
    assert(read() == AURUM_NEWS_UNKNOWN);
    refresh();
    market_terminal.connected = true;
    assert(read() == AURUM_NEWS_UNKNOWN);
}

int main() {
    CheckEntryMarketSafety();
    CheckTerminalCalendar();
    return 0;
}
