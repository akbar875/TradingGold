#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cfloat>
#include <cstdio>
#include <limits>
#include <string>
#include <tuple>
#include <vector>

using string = std::string;
using datetime = long long;
using uint = unsigned int;
#ifdef _WIN32
using ulong = unsigned long long;
#else
using ulong = unsigned long;
#endif

enum ENUM_TIMEFRAMES { PERIOD_M15 = 15, PERIOD_H1 = 60, PERIOD_H4 = 240 };
constexpr int INVALID_HANDLE = -1;
constexpr int MODE_EMA = 1;
constexpr int PRICE_CLOSE = 0;
constexpr int SERIES_SYNCHRONIZED = 1;
constexpr int SYMBOL_POINT = 2;
constexpr double EMPTY_VALUE = std::numeric_limits<double>::max();

struct MqlRates {
    datetime time;
    double open;
    double high;
    double low;
    double close;
    int spread;
};

struct MqlTick {
    datetime time;
    double bid;
    double ask;
    long long time_msc = 0;
};

struct Fixture {
    // Latest first. The normal M15 cutoff is 10:45. The eligible H1 opened at 09:00.
    std::array<datetime, 2> m15{38700, 37800};
    std::array<datetime, 4> h1{36000, 32400, 28800, 25200};
    std::array<datetime, 4> h4{28800, 14400, 3600, 1};
    int m15_bars = 250;
    int h1_bars = 250;
    int h4_bars = 250;
    bool synchronized = true;
    bool h4_synchronized = true;
    int next_handle = 0;
    int create_failure = INVALID_HANDLE;
    int copy_failure = INVALID_HANDLE;
    int calculated = -1;
    bool calculate_on_copy = false;
    bool move_m15_during_copy = false;
    bool move_h4_during_rates = false;
    bool move_m15_during_rates = false;
    bool rates_partial = false;
    bool atr_window_partial = false;
    bool rates_gap = false;
    bool rates_bad_ohlc = false;
    double newer_h1_ema = 2040.0;
    double newer_h4_ema = 2050.0;
    double prior_atr = 2.0;
    double point = 0.01;
    int historical_spread = 10;
    std::vector<int> releases;
    std::vector<std::tuple<int, int, int>> copies;
    std::vector<std::pair<ENUM_TIMEFRAMES, int>> periods;
    std::array<std::array<double, 3>, 10> values{{
        {2020.25}, {2019.5}, {2010.0}, {2000.0}, {63.5},
        {-1.25, -0.75}, {20.0, 30.0, 10.0}, {3.25}, {2015.0}, {1995.0}
    }};
} fixture;

int NewHandle(const string &symbol, ENUM_TIMEFRAMES timeframe, int period) {
    assert(symbol == "XAUUSDm");
    fixture.periods.emplace_back(timeframe, period);
    const int slot = fixture.next_handle++;
    return slot == fixture.create_failure ? INVALID_HANDLE : slot;
}

int iMA(const string &symbol, ENUM_TIMEFRAMES timeframe, int period, int offset, int method, int price) {
    assert(offset == 0 && method == MODE_EMA && price == PRICE_CLOSE);
    return NewHandle(symbol, timeframe, period);
}

int iRSI(const string &symbol, ENUM_TIMEFRAMES timeframe, int period, int price) {
    assert(price == PRICE_CLOSE);
    return NewHandle(symbol, timeframe, period);
}

int iMACD(const string &symbol, ENUM_TIMEFRAMES timeframe, int fast, int slow, int signal, int price) {
    assert(fast == 12 && slow == 26 && signal == 9 && price == PRICE_CLOSE);
    return NewHandle(symbol, timeframe, slow);
}

int iADXWilder(const string &symbol, ENUM_TIMEFRAMES timeframe, int period) {
    return NewHandle(symbol, timeframe, period);
}

int iATR(const string &symbol, ENUM_TIMEFRAMES timeframe, int period) {
    return NewHandle(symbol, timeframe, period);
}

bool IndicatorRelease(int handle) {
    fixture.releases.push_back(handle);
    return true;
}

int PeriodSeconds(ENUM_TIMEFRAMES timeframe) { return 60 * timeframe; }

datetime iTime(const string &, ENUM_TIMEFRAMES timeframe, int shift) {
    if (timeframe == PERIOD_M15)
        return fixture.m15.at(shift);
    return timeframe == PERIOD_H1 ? fixture.h1.at(shift) : fixture.h4.at(shift);
}

int iBarShift(const string &, ENUM_TIMEFRAMES timeframe, datetime timestamp, bool exact) {
    assert((timeframe == PERIOD_H1 || timeframe == PERIOD_H4) && !exact);
    const auto &bars = timeframe == PERIOD_H1 ? fixture.h1 : fixture.h4;
    for (std::size_t shift = 0; shift < bars.size(); ++shift) {
        if (bars[shift] <= timestamp)
            return static_cast<int>(shift);
    }
    return -1;
}

int Bars(const string &, ENUM_TIMEFRAMES timeframe) {
    if (timeframe == PERIOD_M15)
        return fixture.m15_bars;
    return timeframe == PERIOD_H1 ? fixture.h1_bars : fixture.h4_bars;
}

bool SeriesInfoInteger(const string &, ENUM_TIMEFRAMES timeframe, int property) {
    assert(property == SERIES_SYNCHRONIZED);
    return fixture.synchronized && (timeframe != PERIOD_H4 || fixture.h4_synchronized);
}

int BarsCalculated(int handle) {
    if (fixture.calculated >= 0)
        return fixture.calculated;
    return Bars("", fixture.periods.at(handle).first);
}

int CopyBuffer(int handle, int buffer, int shift, int count, double (&values)[1]) {
    assert(shift >= 1 && count == 1);
    fixture.copies.emplace_back(handle, buffer, shift);
    if (fixture.calculate_on_copy)
        fixture.calculated = -1;
    if (handle == fixture.copy_failure)
        return 0;
    values[0] = fixture.values.at(handle).at(buffer);
    if (fixture.periods.at(handle).first == PERIOD_H1 && fixture.h1.at(shift) >= 36000)
        values[0] = fixture.newer_h1_ema;
    if (fixture.periods.at(handle).first == PERIOD_H4 && fixture.h4.at(shift) >= 28800)
        values[0] = fixture.newer_h4_ema;
    if (fixture.move_m15_during_copy) {
        fixture.m15 = {39600, 38700};
        fixture.move_m15_during_copy = false;
    }
    return 1;
}

bool MathIsValidNumber(double value) { return std::isfinite(value); }
double MathMin(double left, double right) { return std::min(left, right); }
double MathMax(double left, double right) { return std::max(left, right); }
double MathAbs(double value) { return std::abs(value); }
double MathRound(double value) { return std::round(value); }
double MathCeil(double value) { return std::ceil(value); }
double MathFloor(double value) { return std::floor(value); }

template <typename T> void ZeroMemory(T &value) { value = {}; }

template <std::size_t Size>
int CopyBuffer(int handle, int buffer, int shift, int count, double (&values)[Size]);

template <std::size_t Size>
int CopyRates(const string &, ENUM_TIMEFRAMES timeframe, int shift, int count, MqlRates (&rates)[Size]) {
    assert(timeframe == PERIOD_M15 && shift == 1 && count <= static_cast<int>(Size));
    if (fixture.rates_partial)
        return count - 1;
    for (int index = 0; index < count; ++index) {
        const datetime time = fixture.m15[1] - (count - 1 - index) * 900;
        rates[index] = {time, 2020.0, 2022.0, 2018.0, 2021.0, 0};
    }
    rates[count - 1].spread = fixture.historical_spread;
    if (fixture.rates_gap)
        rates[0].time -= 900;
    if (fixture.rates_bad_ohlc)
        rates[0].high = 2019.0;
    if (fixture.move_h4_during_rates)
        fixture.h4 = {43200, 28800, 14400, 3600};
    if (fixture.move_m15_during_rates)
        fixture.m15 = {39600, 38700};
    return count;
}

double SymbolInfoDouble(const string &symbol, int property) {
    assert(symbol == "XAUUSDm" && property == SYMBOL_POINT);
    return fixture.point;
}

constexpr int FILE_READ = 1;
constexpr int FILE_WRITE = 2;
constexpr int FILE_BIN = 4;

struct ClaimFile {
    bool locked;
    bool fail_write;
    bool fail_flush;
    int error;
    ulong size;
    long watermark;
} claim_file;

int StringLen(const string &value) { return static_cast<int>(value.size()); }
int StringGetCharacter(const string &value, int index) { return value.at(index); }
string StringFormat(const string &format, uint value) {
    assert(format == "%04X");
    string encoded;
    for (int shift = 12; shift >= 0; shift -= 4)
        encoded += "0123456789ABCDEF"[(value >> shift) & 15];
    return encoded;
}

string StringFormat(const string &format, ulong value) {
    if (format == "AP1-%I64u") return "AP1-" + std::to_string(value);
    assert(format == "%016I64X");
    char encoded[17];
    std::snprintf(encoded, sizeof(encoded), "%016llX", static_cast<unsigned long long>(value));
    return encoded;
}

string IntegerToString(long long value) { return std::to_string(value); }

int FileOpen(const string &path, int flags) {
    assert(!path.empty() && flags == (FILE_READ | FILE_WRITE | FILE_BIN));
    if (claim_file.locked)
        return INVALID_HANDLE;
    claim_file.locked = true;
    return 1;
}
void ResetLastError() { claim_file.error = 0; }
int GetLastError() { return claim_file.error; }
ulong FileSize(int) { return claim_file.size; }
long FileReadLong(int) { return claim_file.watermark; }
bool FileSeek(int, long offset, int origin) { return offset == 0 && origin == SEEK_SET; }
uint FileWriteLong(int, long value) {
    if (claim_file.fail_write)
        return 0;
    claim_file.watermark = value;
    claim_file.size = sizeof(long);
    return sizeof(long);
}
void FileFlush(int) { claim_file.error = claim_file.fail_flush ? 1 : 0; }
void FileClose(int) { claim_file.locked = false; }

#include "Aurum/Setups.mqh"
#include "Aurum/SetupClaims.mqh"

string EnumToString(AurumIndicatorStatus value) {
    return std::array{"INDICATORS_READY", "INDICATOR_HANDLE_FAILED", "INDICATOR_WARMUP",
                      "INDICATOR_DATA_STALE", "INDICATOR_COPY_FAILED", "INDICATOR_VALUE_INVALID",
                      "INDICATOR_BAR_CHANGED"}.at(value);
}

string EnumToString(AurumRegimeReason value) {
    return std::array{"REGIME_DATA_UNSAFE", "REGIME_ATR_SPIKE", "REGIME_SPREAD_TOO_WIDE",
                      "REGIME_HTF_CONFLICT", "REGIME_TREND_CONFIRMED", "REGIME_CONSOLIDATION",
                      "REGIME_INCONCLUSIVE"}.at(value);
}

string EnumToString(AurumSetupReason value) {
    return std::array{"SETUP_DATA_INVALID", "SETUP_REGIME_BLOCKED", "NO_VALID_SETUP",
                      "SETUP_QUOTE_INVALID", "SETUP_INVALIDATED", "PRICE_CHASED",
                      "SETUP_STOP_DISTANCE", "SETUP_CONFIRMED"}.at(value);
}

string EnumToString(AurumSetupClaim value) {
    return std::array{"SETUP_CLAIMED", "DUPLICATE_SIGNAL", "SETUP_STATE_UNAVAILABLE"}.at(value);
}

#include "Aurum/SignalDecision.mqh"
#include "Aurum/TradePlan.mqh"

enum ENUM_ORDER_TYPE { ORDER_TYPE_BUY, ORDER_TYPE_SELL };

struct SizingTerminal {
    bool profit_ok = true;
    bool margin_ok = true;
    double profit_override = -1;
    double margin_per_lot = 500;
    bool override_profit = false;
    bool reject_final_volume = false;
    int profit_calls = 0;
    int margin_calls = 0;
    ENUM_ORDER_TYPE last_side = ORDER_TYPE_BUY;
    double profit_entry = 0;
    double profit_exit = 0;
    double margin_entry = 0;
};

static SizingTerminal sizing_terminal;

bool OrderCalcProfit(ENUM_ORDER_TYPE side, const string &symbol, double volume,
                     double entry, double exit, double &profit) {
    assert(symbol == "XAUUSDm");
    ++sizing_terminal.profit_calls;
    sizing_terminal.last_side = side;
    sizing_terminal.profit_entry = entry;
    sizing_terminal.profit_exit = exit;
    profit = sizing_terminal.override_profit ? sizing_terminal.profit_override
             : (side == ORDER_TYPE_BUY ? exit - entry : entry - exit) * 100 * volume;
    if (sizing_terminal.reject_final_volume && volume > 0.01)
        profit *= 2;
    return sizing_terminal.profit_ok;
}

bool OrderCalcMargin(ENUM_ORDER_TYPE side, const string &symbol, double volume,
                     double entry, double &margin) {
    assert(symbol == "XAUUSDm" && side == sizing_terminal.last_side);
    ++sizing_terminal.margin_calls;
    sizing_terminal.margin_entry = entry;
    margin = volume * sizing_terminal.margin_per_lot;
    return sizing_terminal.margin_ok;
}

#include "Aurum/PositionSizing.mqh"

template <std::size_t Size>
int CopyBuffer(int handle, int buffer, int shift, int count, double (&values)[Size]) {
    assert(handle == HANDLE_ATR && buffer == 0 && shift == 2 &&
           count == AURUM_REGIME_LOOKBACK && count == static_cast<int>(Size));
    fixture.copies.emplace_back(handle, buffer, shift);
    if (fixture.atr_window_partial)
        return count - 1;
    std::fill_n(values, count, fixture.prior_atr);
    return count;
}

const AurumIndicatorPeriods defaults{20, 50, 50, 200, 14, 12, 26, 9, 14, 14, 50, 200};
const AurumRegimeSettings regime_defaults{25.0, 2.0, 0.25, 4.0};

void CheckSnapshot() {
    fixture = {};
    AurumIndicators indicators;
    AurumIndicatorSnapshot snapshot;
    assert(indicators.Create("XAUUSDm", defaults));
    assert((fixture.periods == std::vector<std::pair<ENUM_TIMEFRAMES, int>>{
        {PERIOD_M15, 20}, {PERIOD_M15, 50}, {PERIOD_H1, 50}, {PERIOD_H1, 200},
        {PERIOD_M15, 14}, {PERIOD_M15, 26}, {PERIOD_M15, 14}, {PERIOD_M15, 14},
        {PERIOD_H4, 50}, {PERIOD_H4, 200}
    }));
    assert(indicators.ReadLatest(snapshot) == INDICATORS_READY);
    assert(snapshot.m15_open == 37800 && snapshot.h1_open == 32400 && snapshot.decision_time == 38700);
    assert(snapshot.ema_m15_fast == 2020.25 && snapshot.ema_m15_slow == 2019.5);
    assert(snapshot.ema_h1_fast == 2010.0 && snapshot.ema_h1_slow == 2000.0);
    assert(snapshot.h4_open == 14400 && snapshot.ema_h4_fast == 2015.0 && snapshot.ema_h4_slow == 1995.0);
    assert(snapshot.prior_atr_mean == 2.0 && snapshot.range_price == 4.0 && snapshot.spread_price == 0.1);
    assert(snapshot.rsi == 63.5 && snapshot.macd_main == -1.25 && snapshot.macd_signal == -0.75);
    assert(snapshot.adx == 20.0 && snapshot.plus_di == 30.0 && snapshot.minus_di == 10.0 && snapshot.atr == 3.25);
    assert((fixture.copies == std::vector<std::tuple<int, int, int>>{
        {0, 0, 1}, {1, 0, 1}, {2, 0, 1}, {3, 0, 1}, {4, 0, 1},
        {5, 0, 1}, {5, 1, 1}, {6, 0, 1}, {6, 1, 1}, {6, 2, 1}, {7, 0, 1},
        {8, 0, 1}, {9, 0, 1}, {7, 0, 2}
    }));

    // The H1 series has advanced since the 10:45 decision. The 10:00 H1 (now
    // closed) remains ineligible because its close falls after that cutoff.
    fixture.h1 = {39600, 36000, 32400, 28800};
    fixture.newer_h1_ema = 2063.5;
    fixture.copies.clear();
    assert(indicators.ReadLatest(snapshot) == INDICATORS_READY);
    assert(snapshot.h1_open == 32400 && std::get<2>(fixture.copies.at(2)) == 2);
    assert(snapshot.ema_h1_fast == 2010.0 && snapshot.ema_h1_slow == 2000.0);

    // At exactly 11:00 the 10:00 H1 becomes eligible.
    fixture.m15 = {39600, 38700};
    assert(indicators.ReadLatest(snapshot) == INDICATORS_READY);
    assert(snapshot.h1_open == 36000 && snapshot.decision_time == 39600);
    assert(snapshot.ema_h1_fast == fixture.newer_h1_ema);

    fixture.m15 = {42300, 41400};
    fixture.h1 = {43200, 39600, 36000, 32400};
    fixture.h4 = {43200, 28800, 14400, 3600};
    fixture.newer_h4_ema = 2100.0;
    assert(indicators.ReadLatest(snapshot) == INDICATORS_READY);
    assert(snapshot.h4_open == 14400 && snapshot.ema_h4_fast == 2015.0);
    fixture.m15 = {43200, 42300};
    fixture.h4 = {28800, 14400, 3600, 1};
    assert(indicators.ReadLatest(snapshot) == INDICATOR_WARMUP);
    fixture.h4 = {43200, 28800, 14400, 3600};
    assert(indicators.ReadLatest(snapshot) == INDICATORS_READY);
    assert(snapshot.h4_open == 28800 && snapshot.ema_h4_fast == 2100.0);
    indicators.Release();
}

void CheckFailuresAndRetry() {
    fixture = {};
    AurumIndicators indicators;
    AurumIndicatorSnapshot snapshot;
    assert(indicators.ReadLatest(snapshot) == INDICATOR_HANDLE_FAILED);
    AurumIndicatorPeriods invalid = defaults;
    invalid.ema_h1_slow = invalid.ema_h1_fast;
    assert(!indicators.Create("XAUUSDm", invalid) && fixture.next_handle == 0);
    invalid = defaults;
    invalid.ema_h4_slow = invalid.ema_h4_fast;
    assert(!indicators.Create("XAUUSDm", invalid) && fixture.next_handle == 0);
    assert(indicators.Create("XAUUSDm", defaults));

    fixture.synchronized = false;
    assert(indicators.ReadLatest(snapshot) == INDICATOR_WARMUP && fixture.copies.empty());
    fixture.synchronized = true;
    fixture.h1 = {36000, 28800, 25200, 21600};
    assert(indicators.ReadLatest(snapshot) == INDICATOR_DATA_STALE && fixture.copies.empty());
    fixture.h1 = {36000, 32400, 28800, 25200};
    fixture.h1_bars = 200;
    assert(indicators.ReadLatest(snapshot) == INDICATOR_WARMUP);
    fixture.h1_bars = 201;
    fixture.calculated = 200;
    assert(indicators.ReadLatest(snapshot) == INDICATOR_WARMUP);
    fixture.calculate_on_copy = true;
    assert(indicators.ReadLatest(snapshot) == INDICATORS_READY);
    fixture.calculate_on_copy = false;

    fixture.copy_failure = HANDLE_ATR;
    assert(indicators.ReadLatest(snapshot) == INDICATOR_COPY_FAILED);
    assert(snapshot.decision_time == 0 && snapshot.ema_m15_fast == 0 && snapshot.atr == 0);
    fixture.copy_failure = INVALID_HANDLE;
    for (double value : {EMPTY_VALUE, std::numeric_limits<double>::quiet_NaN(), -1.0}) {
        fixture.values[HANDLE_ATR][0] = value;
        assert(indicators.ReadLatest(snapshot) == INDICATOR_VALUE_INVALID && snapshot.m15_open == 0);
    }
    fixture.values[HANDLE_ATR][0] = 0;
    assert(indicators.ReadLatest(snapshot) == INDICATORS_READY && snapshot.atr == 0);

    fixture.move_m15_during_copy = true;
    assert(indicators.ReadLatest(snapshot) == INDICATOR_BAR_CHANGED && snapshot.h1_open == 0);
    assert(indicators.ReadLatest(snapshot) == INDICATOR_WARMUP);
    fixture.h1 = {39600, 36000, 32400, 28800};
    assert(indicators.ReadLatest(snapshot) == INDICATORS_READY);
    fixture.m15[0] += 900;
    assert(indicators.ReadLatest(snapshot) == INDICATOR_DATA_STALE);
    indicators.Release();
}

void CheckLifecycle() {
    fixture = {};
    AurumIndicators indicators;
    fixture.create_failure = HANDLE_EMA_H4_FAST;
    assert(!indicators.Create("XAUUSDm", defaults));
    assert((fixture.releases == std::vector<int>{0, 1, 2, 3, 4, 5, 6, 7, 9}));
    indicators.Release();
    assert(fixture.releases.size() == 9);
    fixture = {};
    assert(indicators.Create("XAUUSDm", defaults));
    indicators.Release();
    indicators.Release();
    assert(fixture.releases.size() == 10);
    fixture = {};
    assert(indicators.Create("XAUUSDm", defaults));
    AurumIndicatorSnapshot snapshot;
    assert(indicators.ReadLatest(snapshot) == INDICATORS_READY);
    indicators.Release();
}

void ExpectRegime(AurumMarketRegime regime, AurumRegimeDirection direction, AurumRegimeReason reason,
                  const AurumRegimeResult &result) {
    assert(result.regime == regime && result.direction == direction && result.reason == reason);
}

void CheckRegimeBoundariesAndInvalidation() {
    fixture = {};
    AurumIndicators indicators;
    AurumIndicatorSnapshot snapshot;
    AurumRegimeResult result;
    assert(indicators.Create("XAUUSDm", defaults));
    auto evaluate = [&](AurumIndicatorStatus expected = INDICATORS_READY) {
        const auto status = indicators.ReadLatest(snapshot);
        assert(status == expected);
        AurumClassifyRegime(status, snapshot, regime_defaults, result);
    };
    auto expect_unsafe_data = [&](AurumIndicatorStatus status) {
        evaluate(status);
        ExpectRegime(HIGH_VOLATILITY_UNSAFE, REGIME_DIRECTION_BLOCKED, REGIME_DATA_UNSAFE, result);
    };

    evaluate();
    ExpectRegime(RANGE, REGIME_DIRECTION_BLOCKED, REGIME_CONSOLIDATION, result);
    fixture.prior_atr = 1.0;
    fixture.values[HANDLE_ATR][0] = 1.5;
    evaluate(); // Range width is exactly four times the baseline.
    ExpectRegime(RANGE, REGIME_DIRECTION_BLOCKED, REGIME_CONSOLIDATION, result);
    fixture.prior_atr = 0.99;
    evaluate();
    ExpectRegime(REGIME_UNCLASSIFIED, REGIME_DIRECTION_BLOCKED, REGIME_INCONCLUSIVE, result);
    fixture.prior_atr = 2.0;
    fixture.values[HANDLE_ADX][0] = 25.0;
    evaluate(); // ADX equal to the threshold can confirm a trend.
    ExpectRegime(TREND_UP, REGIME_BUY_ALLOWED, REGIME_TREND_CONFIRMED, result);

    std::swap(fixture.values[HANDLE_EMA_H4_FAST], fixture.values[HANDLE_EMA_H4_SLOW]);
    evaluate();
    ExpectRegime(REGIME_UNCLASSIFIED, REGIME_DIRECTION_BLOCKED, REGIME_HTF_CONFLICT, result);
    std::swap(fixture.values[HANDLE_EMA_H1_FAST], fixture.values[HANDLE_EMA_H1_SLOW]);
    std::swap(fixture.values[HANDLE_EMA_M15_FAST], fixture.values[HANDLE_EMA_M15_SLOW]);
    evaluate(); // Higher timeframes and EMA M15 agree, but DI still points up.
    ExpectRegime(REGIME_UNCLASSIFIED, REGIME_DIRECTION_BLOCKED, REGIME_INCONCLUSIVE, result);
    std::swap(fixture.values[HANDLE_ADX][1], fixture.values[HANDLE_ADX][2]);
    evaluate();
    ExpectRegime(TREND_DOWN, REGIME_SELL_ALLOWED, REGIME_TREND_CONFIRMED, result);

    fixture.values[HANDLE_ATR][0] = 4.0;
    fixture.historical_spread = 50;
    evaluate(); // A spike at the exact limit takes priority when both guards fail.
    ExpectRegime(HIGH_VOLATILITY_UNSAFE, REGIME_DIRECTION_BLOCKED, REGIME_ATR_SPIKE, result);
    fixture.values[HANDLE_ATR][0] = 3.99;
    evaluate();
    ExpectRegime(HIGH_VOLATILITY_UNSAFE, REGIME_DIRECTION_BLOCKED, REGIME_SPREAD_TOO_WIDE, result);
    fixture.historical_spread = 49;
    evaluate();
    ExpectRegime(TREND_DOWN, REGIME_SELL_ALLOWED, REGIME_TREND_CONFIRMED, result);

    fixture.h4_bars = 200;
    expect_unsafe_data(INDICATOR_WARMUP);
    assert(snapshot.decision_time == 0);
    fixture.h4_bars = 250;
    fixture.h4_synchronized = false;
    expect_unsafe_data(INDICATOR_WARMUP);
    fixture.h4_synchronized = true;
    fixture.h4 = {28800, 3600, 1, 0};
    expect_unsafe_data(INDICATOR_DATA_STALE);
    fixture.h4 = {28800, 14400, 3600, 1};
    fixture.move_h4_during_rates = true;
    expect_unsafe_data(INDICATOR_BAR_CHANGED);
    fixture.move_h4_during_rates = false;
    fixture.atr_window_partial = true;
    expect_unsafe_data(INDICATOR_COPY_FAILED);
    fixture.atr_window_partial = false;
    fixture.rates_partial = true;
    expect_unsafe_data(INDICATOR_COPY_FAILED);
    fixture.rates_partial = false;
    fixture.rates_gap = true;
    expect_unsafe_data(INDICATOR_DATA_STALE);
    fixture.rates_gap = false;
    fixture.rates_bad_ohlc = true;
    expect_unsafe_data(INDICATOR_VALUE_INVALID);
    fixture.rates_bad_ohlc = false;
    fixture.prior_atr = EMPTY_VALUE;
    expect_unsafe_data(INDICATOR_VALUE_INVALID);
    fixture.prior_atr = 0.0;
    expect_unsafe_data(INDICATOR_VALUE_INVALID);
    fixture.prior_atr = 2.0;
    fixture.historical_spread = 0;
    expect_unsafe_data(INDICATOR_VALUE_INVALID);
    fixture.historical_spread = 10;
    fixture.point = -1.0;
    expect_unsafe_data(INDICATOR_VALUE_INVALID);
    fixture.point = 0.01;
    fixture.values[HANDLE_ATR][0] = 0.0;
    expect_unsafe_data(INDICATORS_READY);
    fixture.values[HANDLE_ATR][0] = 3.25;
    evaluate();
    ExpectRegime(TREND_DOWN, REGIME_SELL_ALLOWED, REGIME_TREND_CONFIRMED, result);

    AurumRegimeSettings invalid = regime_defaults;
    invalid.min_trend_adx = 101.0;
    assert(!AurumValidRegimeSettings(invalid));
    invalid = regime_defaults;
    invalid.atr_spike_ratio = 1.0;
    assert(!AurumValidRegimeSettings(invalid));
    invalid = regime_defaults;
    invalid.max_spread_atr_ratio = std::numeric_limits<double>::quiet_NaN();
    AurumClassifyRegime(INDICATORS_READY, snapshot, invalid, result);
    ExpectRegime(HIGH_VOLATILITY_UNSAFE, REGIME_DIRECTION_BLOCKED, REGIME_DATA_UNSAFE, result);

    indicators.Release();
    expect_unsafe_data(INDICATOR_HANDLE_FAILED);
    fixture.next_handle = 0;
    assert(indicators.Create("XAUUSDm", defaults));
    evaluate();
    ExpectRegime(TREND_DOWN, REGIME_SELL_ALLOWED, REGIME_TREND_CONFIRMED, result);
    indicators.Release();
}

const AurumSetupSettings setup_defaults{12, 3, 0.30, 0.60, 1.50, 3.00};

void CheckSetupHistory() {
    fixture = {};
    AurumIndicators indicators;
    AurumIndicatorSnapshot snapshot;
    AurumSetupHistory history;
    assert(indicators.Create("XAUUSDm", defaults));
    assert(indicators.ReadLatest(snapshot) == INDICATORS_READY);
    assert(indicators.ReadSetupHistory(snapshot, 17, history) == INDICATORS_READY);
    assert(history.count == 17 && history.bars[16].time == snapshot.m15_open);
    assert(history.bars[0].time == snapshot.decision_time - 17 * 900);
    assert((fixture.copies.back() == std::tuple<int, int, int>{HANDLE_EMA_M15_FAST, 0, 2}));

    fixture.rates_partial = true;
    assert(indicators.ReadSetupHistory(snapshot, 17, history) == INDICATOR_COPY_FAILED);
    assert(history.count == 0);
    fixture.rates_partial = false;
    fixture.move_m15_during_rates = true;
    assert(indicators.ReadSetupHistory(snapshot, 17, history) == INDICATOR_BAR_CHANGED);
    assert(history.count == 0);
    fixture.move_m15_during_rates = false;
    fixture.h1 = {39600, 36000, 32400, 28800};
    assert(indicators.ReadLatest(snapshot) == INDICATORS_READY);
    assert(indicators.ReadSetupHistory(snapshot, 17, history) == INDICATORS_READY);
    indicators.Release();
}

struct SetupFixture {
    AurumIndicatorSnapshot snapshot{};
    AurumRegimeResult regime{TREND_UP, REGIME_BUY_ALLOWED, REGIME_TREND_CONFIRMED};
    AurumSetupHistory history{};
    MqlTick tick{38700, 101.25, 101.375};
    AurumSetupSettings settings = setup_defaults;

    explicit SetupFixture(bool breakout) {
        snapshot.m15_open = 37800;
        snapshot.decision_time = 38700;
        snapshot.prior_atr_mean = 1.0;
        history.count = 17;
        history.pullback_ema = breakout ? 96.0 : 100.0;
        for (int index = 0; index < history.count; ++index)
            history.bars[index] = {snapshot.decision_time - (history.count - index) * 900,
                                   99.0, breakout ? 100.0 : 102.0, 98.0, 99.5, 0};
        history.bars[14] = {36000, 99.75, 101.25, 99.625, 101.0, 0};
        history.bars[15] = {36900, 100.75, 101.0, 99.875, 100.625, 0};
        history.bars[16] = {37800, 100.5, 101.375, 100.25, 101.25, 0};
    }

    void Mirror() {
        regime = {TREND_DOWN, REGIME_SELL_ALLOWED, REGIME_TREND_CONFIRMED};
        history.pullback_ema = 200.0 - history.pullback_ema;
        for (int index = 0; index < history.count; ++index) {
            MqlRates &bar = history.bars[index];
            const double high = bar.high;
            bar.high = 200.0 - bar.low;
            bar.low = 200.0 - high;
            bar.open = 200.0 - bar.open;
            bar.close = 200.0 - bar.close;
        }
        tick.bid = 98.625;
        tick.ask = 98.75;
    }

    AurumSetupResult Evaluate() const {
        AurumSetupResult result{SETUP_BUY, TREND_PULLBACK, SETUP_CONFIRMED, 1, 1.0, 1.0};
        AurumEvaluateSetup(snapshot, regime, history, settings, tick, result);
        return result;
    }

    void ExpectWait(AurumSetupReason reason) const {
        const auto result = Evaluate();
        assert(result.action == SETUP_WAIT && result.kind == NO_SETUP && result.reason == reason);
        assert(result.bar_time == 0 && result.key_level == 0 && result.invalidation == 0);
    }
};

void CheckClosedBarSetups() {
    for (bool breakout : {false, true}) {
        SetupFixture input(breakout);
        const AurumSetupKind expected = breakout ? BREAKOUT_RETEST : TREND_PULLBACK;
        const auto buy = input.Evaluate();
        assert(buy.action == SETUP_BUY && buy.kind == expected && buy.reason == SETUP_CONFIRMED);
        assert(buy.bar_time == 37800 && buy.key_level == 100.0 && buy.invalidation == 99.875);
        // Bars outside the committed window, including a hypothetical future bar, are ignored.
        input.history.bars[17] = {38700, 50.0, 300.0, 1.0, 30.0, 0};
        assert(input.Evaluate().kind == expected);
        input.Mirror();
        const auto sell = input.Evaluate();
        assert(sell.action == SETUP_SELL && sell.kind == expected && sell.key_level == 100.0);
        assert(sell.invalidation == 100.125);
        input.tick.bid = 98.0;
        input.ExpectWait(PRICE_CHASED);
    }

    SetupFixture input(true);
    input.history.pullback_ema = 100.0;
    assert(input.Evaluate().kind == BREAKOUT_RETEST); // Both patterns qualify, one result wins.
    input = SetupFixture(true);
    input.history.bars[16].close = 101.0;
    input.ExpectWait(NO_VALID_SETUP); // High pierced retest high, closed price did not.
    input = SetupFixture(true);
    input.history.bars[14].open = 100.0;
    input.history.bars[14].low = 98.0;
    input.ExpectWait(NO_VALID_SETUP); // Breakout body too small.
    input = SetupFixture(true);
    input.history.bars[15].close = 99.9;
    input.ExpectWait(NO_VALID_SETUP); // Retest closed back inside.
    input = SetupFixture(true);
    input.history.bars[13] = input.history.bars[14];
    input.history.bars[13].time = 35100;
    input.history.bars[14] = {36000, 100.5, 100.6, 99.75, 100.25, 0};
    assert(input.Evaluate().kind == BREAKOUT_RETEST); // Level remains frozen from before breakout.
    input.history.bars[14].close = 99.9;
    input.ExpectWait(NO_VALID_SETUP); // An intervening close cancels the breakout.
    input = SetupFixture(true);
    input.history.bars[12] = input.history.bars[14];
    input.history.bars[12].time = 34200;
    input.history.bars[13] = {35100, 100.5, 100.6, 100.1, 100.25, 0};
    input.history.bars[14] = {36000, 100.5, 100.6, 100.1, 100.25, 0};
    assert(input.Evaluate().kind == BREAKOUT_RETEST); // Exactly three bars to retest.
    input = SetupFixture(true);
    input.history.bars[11] = input.history.bars[14];
    input.history.bars[11].time = 33300;
    input.history.bars[12] = {34200, 100.5, 100.6, 100.1, 100.25, 0};
    input.history.bars[13] = {35100, 100.5, 100.6, 100.1, 100.25, 0};
    input.history.bars[14] = {36000, 100.5, 100.6, 100.1, 100.25, 0};
    input.ExpectWait(NO_VALID_SETUP); // Breakout four bars before retest exceeds the limit.
    input = SetupFixture(false);
    input.history.bars[16].low = 99.875;
    input.ExpectWait(NO_VALID_SETUP); // Confirmation wick reached the invalidation.
    input = SetupFixture(false);
    input.tick.ask = 101.5;
    assert(input.Evaluate().action == SETUP_BUY);
    input.tick.ask = 101.501;
    input.ExpectWait(PRICE_CHASED);
    input.tick = {38700, 99.875, 100.0};
    input.ExpectWait(SETUP_INVALIDATED);
    input.tick = {38699, 101.25, 101.375};
    input.ExpectWait(SETUP_QUOTE_INVALID);
    input.tick.time = 39600;
    input.ExpectWait(SETUP_QUOTE_INVALID);
    input.tick = {38700, 101.25, 101.0};
    input.ExpectWait(SETUP_QUOTE_INVALID);
    input.tick.ask = 101.375;
    input.settings.max_stop_atr = 1.0;
    input.ExpectWait(SETUP_STOP_DISTANCE);
    input = SetupFixture(false);
    input.regime = {RANGE, REGIME_DIRECTION_BLOCKED, REGIME_CONSOLIDATION};
    input.ExpectWait(SETUP_REGIME_BLOCKED);
    input = SetupFixture(false);
    input.history.bars[0].time += 900;
    input.ExpectWait(SETUP_DATA_INVALID);
    input = SetupFixture(false);
    input.history.bars[0].low = EMPTY_VALUE;
    input.ExpectWait(SETUP_DATA_INVALID);
    input = SetupFixture(false);
    input.settings.zone_atr = std::numeric_limits<double>::quiet_NaN();
    input.ExpectWait(SETUP_DATA_INVALID);
}

void CheckSetupClaims() {
    claim_file = {};
    const string path = AurumSetupClaimPath("XAUUSDm");
    assert(path == "Aurum_setup_m15_005800410055005500530044006D.bin");
    assert(path != AurumSetupClaimPath("XAUUSDM"));
    datetime watermark = 0;
    claim_file.locked = true;
    assert(AurumClaimSetupBar(path, 37800, false, watermark) == SETUP_STATE_UNAVAILABLE);
    assert(watermark == 0);
    claim_file.locked = false;
    assert(AurumClaimSetupBar(path, 37800, false, watermark) == SETUP_CLAIMED);
    assert(AurumClaimSetupBar(path, 37800, false, watermark) == DUPLICATE_SIGNAL);
    datetime after_restart = 0;
    assert(AurumClaimSetupBar(path, 37800, false, after_restart) == DUPLICATE_SIGNAL);
    assert(AurumClaimSetupBar(path, 36900, false, after_restart) == DUPLICATE_SIGNAL);
    claim_file.fail_write = true;
    assert(AurumClaimSetupBar(path, 38700, false, after_restart) == SETUP_STATE_UNAVAILABLE);
    assert(after_restart == 37800 && !claim_file.locked);
    claim_file.fail_write = false;
    assert(AurumClaimSetupBar(path, 38700, false, after_restart) == SETUP_CLAIMED);
    claim_file.fail_flush = true;
    assert(AurumClaimSetupBar(path, 39600, false, after_restart) == SETUP_STATE_UNAVAILABLE);
    assert(after_restart == 38700 && !claim_file.locked);
    claim_file.size = 1;
    assert(AurumClaimSetupBar(path, 40500, false, after_restart) == SETUP_STATE_UNAVAILABLE);
    datetime tester = 0;
    assert(AurumClaimSetupBar(path, 37800, true, tester) == SETUP_CLAIMED);
    assert(AurumClaimSetupBar(path, 37800, true, tester) == DUPLICATE_SIGNAL);
    tester = 0;
    assert(AurumClaimSetupBar(path, 37800, true, tester) == SETUP_CLAIMED);
}

void SetSignalIndicators(AurumIndicatorSnapshot &snapshot, AurumSetupAction action) {
    const int side = action == SETUP_BUY ? 1 : -1;
    snapshot.ema_h1_fast = 100 + side;
    snapshot.ema_h1_slow = 100;
    snapshot.ema_h4_fast = 100 + side;
    snapshot.ema_h4_slow = 100;
    snapshot.ema_m15_fast = 100 + side;
    snapshot.ema_m15_slow = 100;
    snapshot.plus_di = 20 + side;
    snapshot.minus_di = 20;
    snapshot.atr = 1;
    snapshot.spread_price = 0.1;
    snapshot.range_price = 4;
    snapshot.adx = regime_defaults.min_trend_adx;
    snapshot.rsi = 50 + side;
    snapshot.macd_main = side;
    snapshot.macd_signal = 0;
}

void ExpectSignalReasons(const AurumSignalResult &result, std::initializer_list<string> reasons) {
    assert(result.reason_count == static_cast<int>(reasons.size()));
    assert(std::equal(reasons.begin(), reasons.end(), result.reasons));
}

void CheckSignalScoring() {
    const string scope = AurumSignalScope(42, "Fixture-Demo", "XAUUSDm");
    for (bool breakout : {false, true}) {
        for (const auto side : {SETUP_BUY, SETUP_SELL}) {
            SetupFixture input(breakout);
            if (side == SETUP_SELL)
                input.Mirror();
            SetSignalIndicators(input.snapshot, side);
            AurumSignalResult result;
            const auto evaluate = [&] {
                const auto setup = input.Evaluate();
                AurumEvaluateSignal(INDICATORS_READY, input.snapshot, regime_defaults, input.regime,
                                    INDICATORS_READY, setup, scope, false, result);
            };

            evaluate();
            assert(result.technical_score == 100 && result.candidate.action == side);
            assert(result.candidate.kind == (breakout ? BREAKOUT_RETEST : TREND_PULLBACK));
            assert(result.candidate.reason == SETUP_CONFIRMED && !result.signal_id.empty());
            ExpectSignalReasons(result, {});
            const auto valid = input.Evaluate();
            AurumEvaluateSignal(INDICATORS_READY, input.snapshot, regime_defaults, input.regime,
                                INDICATORS_READY, valid, scope, false, result);
            assert(result.reason_count == 0 && result.candidate.action == side);
            AurumEvaluateSignal(INDICATORS_READY, input.snapshot, regime_defaults, input.regime,
                                INDICATORS_READY, valid, scope, true, result);
            ExpectSignalReasons(result, {"NEWS_UNKNOWN"});
            int total_weight = 0;
            for (const auto &part : result.parts) {
                assert(part.passed && !part.rule.empty());
                total_weight += part.weight;
            }
            assert(total_weight == result.technical_score);
            assert(result.parts[0].observed == result.candidate.key_level);
            assert(result.parts[0].reference == result.candidate.invalidation);
            assert(result.parts[3].observed == regime_defaults.min_trend_adx);

            const string id = result.signal_id;
            input.history.bars[17] = {38700, 50.0, 300.0, 1.0, 30.0, 0};
            ++input.tick.time;
            input.tick.ask += 0.025;
            evaluate();
            assert(result.signal_id == id && result.technical_score == 100);
            input.snapshot.macd_main = input.snapshot.macd_signal;
            input.snapshot.rsi = 50;
            evaluate();
            assert(result.signal_id == id && result.technical_score == 75);
            assert(!result.parts[4].passed && !result.parts[5].passed);
        }
    }
}

void CheckSignalGatesAndClaims() {
    SetupFixture input(false);
    SetSignalIndicators(input.snapshot, SETUP_BUY);
    const auto setup = input.Evaluate();
    const string scope = AurumSignalScope(42, "Fixture-Demo", "XAUUSDm");
    AurumSignalResult result;
    const auto evaluate = [&](AurumIndicatorStatus status, AurumIndicatorStatus setup_status,
                              const AurumSetupResult &candidate, const string &identity,
                              bool require_news, bool require_ai) {
        AurumEvaluateSignal(status, input.snapshot, regime_defaults, input.regime, setup_status,
                            candidate, identity, require_news, result);
        const auto ai_block = AurumAIBlock(require_ai, "ML_NOT_CONFIGURED", "", result);
        if (!ai_block.empty())
            AurumAddSignalReason(result, ai_block);
    };
    const auto no_candidate = [&] {
        assert(result.technical_score == -1 && result.candidate.action == SETUP_WAIT);
        assert(result.signal_id.empty() && result.parts[0].weight == 0);
    };

    evaluate(INDICATORS_READY, INDICATORS_READY, setup, scope, true, true);
    assert(result.technical_score == 100);
    ExpectSignalReasons(result, {"NEWS_UNKNOWN", "ML_NOT_CONFIGURED"});

    const string id = result.signal_id;
    AurumEvaluateSignal(INDICATORS_READY, input.snapshot, regime_defaults, input.regime, INDICATORS_READY,
                        setup, scope, true, result, AURUM_NEWS_CLEAR);
    assert(result.reason_count == 0 && result.signal_id == id);
    AurumEvaluateSignal(INDICATORS_READY, input.snapshot, regime_defaults, input.regime, INDICATORS_READY,
                        setup, scope, true, result, AURUM_NEWS_BLOCKED,
                        "ROLLOVER_BLOCK", "REGIME_SPREAD_TOO_WIDE");
    ExpectSignalReasons(result, {"REGIME_SPREAD_TOO_WIDE", "ROLLOVER_BLOCK", "NEWS_BLOCK"});
    assert(result.technical_score == 100 && result.signal_id == id);
    AurumEvaluateSignal(INDICATORS_READY, input.snapshot, regime_defaults, input.regime, INDICATORS_READY,
                        setup, scope, true, result, AURUM_NEWS_CLEAR, "",
                        "SPREAD_QUOTE_INVALID");
    ExpectSignalReasons(result, {"SPREAD_QUOTE_INVALID"});
    no_candidate();
    evaluate(INDICATORS_READY, INDICATORS_READY, setup, scope, true, true);
    claim_file = {};
    string path;
    datetime watermark = 0;
    assert(AurumClaimSignalDiagnostic(scope, false, path, watermark, result));
    const string original_path = path;
    path.clear();
    watermark = 0;
    evaluate(INDICATORS_READY, INDICATORS_READY, setup, scope, true, false);
    assert(!AurumClaimSignalDiagnostic(scope, false, path, watermark, result));
    assert(path == original_path && result.signal_id == id);
    ExpectSignalReasons(result, {"NEWS_UNKNOWN", "DUPLICATE_SIGNAL"});

    const string other_account = AurumSignalScope(43, "Fixture-Demo", "XAUUSDm");
    claim_file = {};
    claim_file.locked = true;
    evaluate(INDICATORS_READY, INDICATORS_READY, setup, other_account, false, false);
    assert(!AurumClaimSignalDiagnostic(other_account, false, path, watermark, result));
    assert(path != original_path && watermark == 0);
    ExpectSignalReasons(result, {"SETUP_STATE_UNAVAILABLE"});
    no_candidate();
    claim_file.locked = false;
    evaluate(INDICATORS_READY, INDICATORS_READY, setup, other_account, false, false);
    assert(AurumClaimSignalDiagnostic(other_account, false, path, watermark, result));
    assert(result.signal_id != id && watermark == setup.bar_time);

    evaluate(INDICATOR_DATA_STALE, INDICATORS_READY, setup, scope, true, true);
    ExpectSignalReasons(result, {"INDICATOR_DATA_STALE", "NEWS_UNKNOWN", "ML_NOT_CONFIGURED"});
    no_candidate();
    evaluate(INDICATORS_READY, INDICATOR_BAR_CHANGED, setup, scope, true, false);
    ExpectSignalReasons(result, {"INDICATOR_BAR_CHANGED", "NEWS_UNKNOWN"});
    no_candidate();
    evaluate(INDICATORS_READY, INDICATORS_READY, setup, "", false, false);
    ExpectSignalReasons(result, {"SIGNAL_ACCOUNT_INVALID"});
    no_candidate();
    input.tick.ask = 103;
    evaluate(INDICATORS_READY, INDICATORS_READY, input.Evaluate(), scope, false, false);
    ExpectSignalReasons(result, {"PRICE_CHASED"});
    no_candidate();
    input.tick.time = input.snapshot.decision_time + 900;
    evaluate(INDICATORS_READY, INDICATORS_READY, input.Evaluate(), scope, true, false);
    ExpectSignalReasons(result, {"SETUP_QUOTE_INVALID", "NEWS_UNKNOWN"});
    no_candidate();
    input.tick = {38700, 101.25, 101.375};
    input.history.bars[16].close = 100.75;
    evaluate(INDICATORS_READY, INDICATORS_READY, input.Evaluate(), scope, false, false);
    ExpectSignalReasons(result, {"NO_VALID_SETUP"});
    no_candidate();
    input.snapshot.rsi = std::numeric_limits<double>::quiet_NaN();
    evaluate(INDICATORS_READY, INDICATORS_READY, setup, scope, false, false);
    ExpectSignalReasons(result, {"SIGNAL_DATA_INVALID"});
    no_candidate();

    SetSignalIndicators(input.snapshot, SETUP_BUY);
    input.snapshot.ema_h4_fast = 98;
    const auto classify = [&] {
        AurumClassifyRegime(INDICATORS_READY, input.snapshot, regime_defaults, input.regime);
    };
    classify();
    evaluate(INDICATORS_READY, INDICATORS_READY, input.Evaluate(), scope, true, true);
    ExpectSignalReasons(result, {"NEWS_UNKNOWN", "REGIME_HTF_CONFLICT", "ML_NOT_CONFIGURED"});
    no_candidate();
    input.snapshot.atr = 2;
    input.snapshot.spread_price = 0.25;
    classify();
    evaluate(INDICATORS_READY, INDICATORS_READY, input.Evaluate(), scope, true, true);
    ExpectSignalReasons(result, {"REGIME_ATR_SPIKE", "REGIME_SPREAD_TOO_WIDE", "NEWS_UNKNOWN",
                                 "REGIME_HTF_CONFLICT", "ML_NOT_CONFIGURED"});
    no_candidate();

    SetSignalIndicators(input.snapshot, SETUP_BUY);
    classify();
    auto stale_candidate = setup;
    stale_candidate.bar_time -= 900;
    evaluate(INDICATORS_READY, INDICATORS_READY, stale_candidate, scope, false, false);
    ExpectSignalReasons(result, {"SIGNAL_CANDIDATE_INVALID"});
    no_candidate();
    stale_candidate.action = SETUP_WAIT;
    evaluate(INDICATORS_READY, INDICATORS_READY, stale_candidate, scope, false, false);
    ExpectSignalReasons(result, {"SIGNAL_CANDIDATE_INVALID"});
    no_candidate();
}

void CheckFinalSignalAndAi() {
    for (auto side : {SETUP_BUY, SETUP_SELL}) {
        SetupFixture input(false);
        if (side == SETUP_SELL)
            input.Mirror();
        SetSignalIndicators(input.snapshot, side);
        const auto scope = AurumSignalScope(42, "Fixture-Demo", "XAUUSDm");
        AurumSignalResult technical;
        AurumEvaluateSignal(INDICATORS_READY, input.snapshot, regime_defaults, input.regime,
                            INDICATORS_READY, input.Evaluate(), scope, false, technical);
        const string matching = side == SETUP_BUY ? "BUY" : "SELL";
        const string opposite = side == SETUP_BUY ? "SELL" : "BUY";
        const auto decide = [&](bool required, const string &status, const string &model_action) {
            auto result = technical;
            const auto block = AurumAIBlock(required, status, model_action, result);
            if (!block.empty())
                AurumAddSignalReason(result, block);
            return AurumDecisionAction(result, true, true);
        };

        assert(decide(true, "BRIDGE_VALID", matching) == matching);
        assert(decide(false, "ML_NOT_CONFIGURED", "") == matching);
        assert(decide(false, "BRIDGE_VALID", opposite) == "WAIT");
        assert(decide(false, "BRIDGE_VALID", "WAIT") == "WAIT");
        assert(decide(true, "BRIDGE_VALID", "") == "WAIT");
        assert(decide(true, "", "") == "WAIT");
        for (const string status : {"ML_NOT_CONFIGURED", "ML_MODEL_EXPIRED", "BRIDGE_STALE",
                                    "BRIDGE_CHECKSUM", "BRIDGE_CONTEXT_MISMATCH", "BRIDGE_BLOCKED"}) {
            assert(decide(true, status, "") == "WAIT");
            assert(decide(false, status, "") == matching);
        }
        assert(AurumDecisionAction(technical, false, true) == "WAIT");
        assert(AurumDecisionAction(technical, true, false) == "WAIT");
        assert(AurumRecheckAI(true, "BRIDGE_VALID", "BRIDGE_STALE", "", technical) ==
               "BRIDGE_STALE");
        assert(AurumRecheckAI(false, "BRIDGE_VALID", "BRIDGE_BLOCKED", "", technical) ==
               "ML_CONTEXT_CHANGED");
        assert(AurumRecheckAI(true, "BRIDGE_VALID", "BRIDGE_VALID", opposite, technical) ==
               "ML_DISAGREES");
        assert(AurumRecheckAI(true, "BRIDGE_VALID", "BRIDGE_VALID", matching, technical).empty());
        AurumAddSignalBlock(technical, "NEWS_UNKNOWN");
        assert(decide(true, "BRIDGE_VALID", matching) == "WAIT");
    }

    AurumSignalResult missing{};
    assert(AurumAIBlock(true, "BRIDGE_VALID", "BUY", missing).empty());
    assert(AurumDecisionAction(missing, true, true) == "WAIT");

    long bar{}, utc_offset{};
    for (long offset : {-18000, 0, 7200, 10800, 19800}) {
        assert(AurumSignalUtc(1807 + offset + 86400, 1805 + 86400, 1804 + offset + 86400,
                              900 + offset + 86400, 1800 + offset + 86400, 30, bar, utc_offset));
        assert(bar == 900 + 86400 && utc_offset == offset);
    }
    assert(!AurumSignalUtc(9010, 1800, 9010, 8100, 9000, 30, bar, utc_offset));
    assert(!AurumSignalUtc(9040, 1840, 9009, 8100, 9000, 30, bar, utc_offset));
    assert(!AurumSignalUtc(9010, 1810, 9010, 4500, 9000, 30, bar, utc_offset));
    assert(!AurumSignalUtc(9000, 1799, 9000, 8100, 9000, 30, bar, utc_offset));
    assert(bar == 0 && utc_offset == 0);
}

void CheckSignalIdentity() {
    const auto id = [](long login, const string &server, const string &symbol, ENUM_TIMEFRAMES frame,
                       datetime bar, AurumSetupKind kind, AurumSetupAction side) {
        return AurumSignalId(AurumSignalScope(login, server, symbol), frame, bar, kind, side);
    };
    const string original = id(42, "Fixture-Demo", "XAUUSDm", PERIOD_M15, 37800, TREND_PULLBACK, SETUP_BUY);
    assert(original == "AUR1-155F9947B3855F5A");
    assert(id(43, "Fixture-Demo", "XAUUSDm", PERIOD_M15, 37800, TREND_PULLBACK, SETUP_BUY) != original);
    assert(id(42, "Other-Demo", "XAUUSDm", PERIOD_M15, 37800, TREND_PULLBACK, SETUP_BUY) != original);
    assert(id(42, "Fixture-Demo", "XAUUSDM", PERIOD_M15, 37800, TREND_PULLBACK, SETUP_BUY) != original);
    assert(id(42, "Fixture-Demo", "XAUUSDm", PERIOD_H1, 37800, TREND_PULLBACK, SETUP_BUY) != original);
    assert(id(42, "Fixture-Demo", "XAUUSDm", PERIOD_M15, 38700, TREND_PULLBACK, SETUP_BUY) != original);
    assert(id(42, "Fixture-Demo", "XAUUSDm", PERIOD_M15, 37800, BREAKOUT_RETEST, SETUP_BUY) != original);
    assert(id(42, "Fixture-Demo", "XAUUSDm", PERIOD_M15, 37800, TREND_PULLBACK, SETUP_SELL) != original);
    assert(id(0, "Fixture-Demo", "XAUUSDm", PERIOD_M15, 37800, TREND_PULLBACK, SETUP_BUY).empty());
    assert(id(42, "Fixture-Demo", "XAUUSDm", PERIOD_M15, 37800, NO_SETUP, SETUP_WAIT).empty());
    assert(AurumSignalScope(42, "a1:", "b") != AurumSignalScope(42, "a", "1:b"));
}

void CheckTradePlan() {
    SetupFixture input(false);
    constexpr AurumPlanSettings defaults{0.20, 2.0, 0.0, 30};
    constexpr AurumPlanBroker broker_defaults{0.01, 0.05, 10, 10};
    AurumPlanSettings settings = defaults;
    AurumPlanBroker broker = broker_defaults;
    AurumTradePlan plan{};
    auto candidate = input.Evaluate();
    const auto evaluate = [&](datetime now, int deviation_points = 0) {
        return AurumEvaluateTradePlan(input.snapshot, candidate, input.history, input.settings,
                                      settings, broker, input.tick, now, plan, deviation_points);
    };
    const auto expect_wait = [&](AurumPlanStatus expected) {
        plan.entry = 100;
        plan.expires_at = 1;
        plan.take_profit = 110;
        assert(evaluate(input.tick.time) == expected);
        assert(plan.entry == 0 && plan.expires_at == 0 && plan.take_profit == 0 && plan.net_rr == 0);
    };
    const auto near = [](double actual, double expected) { assert(std::abs(actual - expected) < 1e-9); };

    assert(evaluate(input.tick.time) == PLAN_VALID);
    near(plan.entry, input.tick.ask);
    near(plan.zone_low, 100.0);
    near(plan.zone_high, 101.5);
    near(plan.stop_loss, 99.65);
    near(plan.take_profit, 104.85);
    near(plan.spread, 0.125);
    assert(plan.net_rr >= 2.0 && plan.expires_at == input.tick.time + 30 && plan.obstacle_close_price == 0);
    assert(evaluate(input.tick.time, 5) == PLAN_VALID);
    near(plan.entry, input.tick.ask);
    near(plan.take_profit, 105.0);
    assert(plan.net_rr >= 2.0);
    assert(evaluate(input.tick.time, 30) == PLAN_ENTRY_OUTSIDE_ZONE);
    assert(plan.entry == 0 && plan.take_profit == 0);

    input.history.bars[3].high = 106.0;
    input.history.bars[8].high = 105.1;
    input.history.bars[17] = {input.snapshot.decision_time, 103, 104, 1, 103, 0};
    assert(evaluate(input.tick.time) == PLAN_VALID);
    near(plan.obstacle_close_price, 105.1);
    settings.round_trip_cost_price = 0.05;
    assert(evaluate(input.tick.time) == PLAN_VALID);
    near(plan.take_profit, 105.0);
    near(plan.net_rr, (105.0 - input.tick.ask - 0.05) / (input.tick.ask - 99.65 + 0.05));
    input.history.bars[8].high = 105.0; // After grid rounding TP would sit on the pivot.
    expect_wait(PLAN_RR_TOO_LOW);
    settings = defaults;
    input.history.bars[8].high = 104.0;
    expect_wait(PLAN_RR_TOO_LOW);
    input.history.bars[3].high = input.history.bars[8].high = 102.0;

    input.settings.max_stop_atr = 1.71; // Setup's raw risk passes. Buffer alone fits. Final tick risk fails.
    assert(input.Evaluate().reason == SETUP_CONFIRMED);
    expect_wait(PLAN_STOP_DISTANCE);
    input.settings = setup_defaults;
    broker.stops_points = 161; // Entry-to-stop is 1.725. Broker measures 1.60 from Bid.
    expect_wait(BROKER_STOP_INVALID);
    broker.stops_points = 160;
    assert(evaluate(input.tick.time) == PLAN_VALID);
    broker.freeze_points = 160;
    expect_wait(BROKER_STOP_INVALID);
    broker = broker_defaults;
    broker.tick_size = std::numeric_limits<double>::quiet_NaN();
    expect_wait(PLAN_BROKER_DATA_INVALID);
    broker = broker_defaults;
    settings.round_trip_cost_price = -1;
    expect_wait(PLAN_INPUT_INVALID);
    settings = defaults;

    assert(evaluate(input.tick.time - 1) == PLAN_QUOTE_STALE);
    assert(evaluate(input.tick.time + 29) == PLAN_VALID);
    assert(evaluate(input.tick.time + 30) == PLAN_QUOTE_STALE && plan.entry == 0);
    input.tick.time = input.snapshot.decision_time + 899;
    assert(evaluate(input.tick.time) == PLAN_VALID && plan.expires_at == input.tick.time + 1);
    assert(evaluate(input.tick.time + 1) == PLAN_QUOTE_STALE && plan.entry == 0);
    input.tick.ask = 101.55;
    expect_wait(PLAN_ENTRY_OUTSIDE_ZONE);
    input.tick.ask = 101.375;
    input.tick.bid = candidate.invalidation;
    expect_wait(PLAN_ENTRY_OUTSIDE_ZONE);
    input.tick.bid = input.tick.ask + 0.01;
    expect_wait(PLAN_INPUT_INVALID);

    input = SetupFixture(true);
    input.Mirror();
    candidate = input.Evaluate();
    assert(candidate.kind == BREAKOUT_RETEST && candidate.action == SETUP_SELL);
    input.history.bars[3].low = 94.0;
    assert(evaluate(input.tick.time) == PLAN_VALID);
    near(plan.entry, input.tick.bid);
    near(plan.stop_loss, 100.45);
    near(plan.take_profit, 94.95);
    near(plan.obstacle_close_price, 94.125);
    broker.stops_points = 171; // SELL stops distance uses Ask.
    expect_wait(BROKER_STOP_INVALID);
    broker = broker_defaults;
    input.history.bars[0].time -= 900;
    expect_wait(PLAN_INPUT_INVALID);
    input.history.bars[0].time += 900;
    ++candidate.bar_time;
    expect_wait(PLAN_INPUT_INVALID);

    AurumSignalResult signal{};
    AurumAddSignalReason(signal, "SIGNAL_ONLY_MODE");
    AurumAddSignalBlock(signal, "PLAN_RR_TOO_LOW");
    ExpectSignalReasons(signal, {"PLAN_RR_TOO_LOW"});
    signal = {};
    AurumAddSignalReason(signal, "NEWS_UNKNOWN");
    AurumAddSignalReason(signal, "AI_UNAVAILABLE");
    AurumAddSignalBlock(signal, "PLAN_RR_TOO_LOW");
    ExpectSignalReasons(signal, {"NEWS_UNKNOWN", "AI_UNAVAILABLE", "PLAN_RR_TOO_LOW"});
}

void CheckPositionSizing() {
    const auto nan = std::numeric_limits<double>::quiet_NaN();
    AurumSizingSettings settings{0.25, 0.05, 15, true};
    AurumSizingAccount account{3500, 100, 2000};
    AurumVolumeRules broker{0.01, 0.01, 2};
    AurumTradePlan plan{};
    plan.expires_at = 100;
    plan.entry = 100;
    plan.zone_low = 99;
    plan.zone_high = 101;
    plan.stop_loss = 99;
    plan.round_trip_cost_price = 0.5;
    plan.spread = 0.4; // Already reflected in the plan prices.
    AurumSetupAction side = SETUP_BUY;
    AurumPositionSize size{};
    datetime now = 99;
    auto evaluate = [&]() {
        return AurumEvaluatePositionSize("XAUUSDm", side, plan, now, settings, account, broker, size);
    };
    auto expect_wait = [&](AurumSizingStatus status) {
        size = {1, 1, 1, 1, 1, 1};
        assert(evaluate() == status);
        assert(size.volume == 0 && size.risk_budget == 0 && size.estimated_loss == 0 &&
               size.margin_budget == 0 && size.estimated_margin == 0 && size.adverse_entry == 0);
    };
    auto near = [](double actual, double expected) { assert(std::abs(actual - expected) < 1e-10); };

    sizing_terminal = {};
    assert(evaluate() == SIZING_VALID);
    assert(sizing_terminal.profit_calls == 2 && sizing_terminal.margin_calls == 1);
    assert(sizing_terminal.last_side == ORDER_TYPE_BUY && sizing_terminal.profit_entry == 101 &&
           sizing_terminal.profit_exit == 98.5 && sizing_terminal.margin_entry == 100);
    near(size.volume, 0.03);
    near(size.risk_budget, 8.75);
    near(size.estimated_loss, 7.5);
    near(size.margin_budget, 15);
    near(size.estimated_margin, 15);
    assert(size.adverse_entry == 101);
    account.free_margin = 99.99;
    expect_wait(INSUFFICIENT_MARGIN);
    account.free_margin = 100;

    side = SETUP_SELL;
    plan.stop_loss = 101;
    assert(evaluate() == SIZING_VALID);
    assert(sizing_terminal.last_side == ORDER_TYPE_SELL && sizing_terminal.profit_entry == 99 &&
           sizing_terminal.profit_exit == 101.5 && sizing_terminal.margin_entry == 100);
    near(size.volume, 0.03);
    settings.max_lot = 0.027;
    assert(evaluate() == SIZING_VALID);
    near(size.volume, 0.02);
    settings.max_lot = 0.05;
    broker.maximum = 0.029;
    assert(evaluate() == SIZING_VALID);
    near(size.volume, 0.02);
    broker = {0.025, 0.025, 2};
    assert(evaluate() == SIZING_VALID);
    near(size.volume, 0.025);
    broker = {0.01, 0.01, 2};
    account = {1000, 100, 2000};
    assert(evaluate() == SIZING_VALID);
    near(size.volume, 0.01);
    near(size.estimated_loss, 2.5);
    account.equity = 999.99;
    const int margins_before = sizing_terminal.margin_calls;
    expect_wait(RISK_TOO_HIGH);
    assert(sizing_terminal.margin_calls == margins_before);

    account = {3500, 100, 500};
    const int profits_before = sizing_terminal.profit_calls;
    expect_wait(LEVERAGE_MISMATCH);
    assert(sizing_terminal.profit_calls == profits_before);
    settings.require_leverage_2000 = false;
    assert(evaluate() == SIZING_VALID);
    near(size.volume, 0.03);
    account.leverage = 0;
    expect_wait(SIZING_ACCOUNT_INVALID);
    account = {3500, 100, 2000};
    account.equity = nan;
    expect_wait(SIZING_ACCOUNT_INVALID);
    account = {3500, -1, 2000};
    expect_wait(INSUFFICIENT_MARGIN);
    account.free_margin = 100;
    settings.max_margin_percent = nan;
    expect_wait(SIZING_INPUT_INVALID);
    settings.max_margin_percent = 15;

    broker.step = 0;
    expect_wait(SIZING_VOLUME_INVALID);
    broker.step = 0.006;
    expect_wait(SIZING_VOLUME_INVALID);
    broker.step = 0.01;
    settings.max_lot = 0.009;
    expect_wait(SIZING_VOLUME_INVALID);
    settings.max_lot = 0.05;
    now = plan.expires_at;
    expect_wait(SIZING_INPUT_INVALID);
    now = 99;
    plan.stop_loss = 99;
    expect_wait(SIZING_INPUT_INVALID);
    plan.stop_loss = 101;

    sizing_terminal.profit_ok = false;
    expect_wait(RISK_CALC_FAILED);
    sizing_terminal.profit_ok = true;
    sizing_terminal.override_profit = true;
    for (double invalid : {0.0, 1.0, nan, -EMPTY_VALUE}) {
        sizing_terminal.profit_override = invalid;
        expect_wait(RISK_CALC_FAILED);
    }
    sizing_terminal.override_profit = false;
    sizing_terminal.reject_final_volume = true;
    expect_wait(RISK_TOO_HIGH);
    sizing_terminal.reject_final_volume = false;
    sizing_terminal.margin_ok = false;
    expect_wait(MARGIN_CALC_FAILED);
    sizing_terminal.margin_ok = true;
    for (double invalid : {0.0, -1.0, nan}) {
        sizing_terminal.margin_per_lot = invalid;
        expect_wait(MARGIN_CALC_FAILED);
    }
    sizing_terminal.margin_per_lot = 500;
    assert(evaluate() == SIZING_VALID);

    AurumSignalResult signal{};
    AurumAddSignalReason(signal, "NEWS_UNKNOWN");
    AurumAddSignalReason(signal, "AI_UNAVAILABLE");
    AurumAddSignalBlock(signal, "LEVERAGE_MISMATCH");
    ExpectSignalReasons(signal, {"NEWS_UNKNOWN", "AI_UNAVAILABLE", "LEVERAGE_MISMATCH"});
}

void CheckPositionTrailInputs() {
    fixture = {};
    AurumIndicators indicators;
    assert(indicators.Create("XAUUSDm", defaults));
    fixture.h4_synchronized = false;
    double atr = 0, close = 0, low = 0, high = 0;
    datetime cutoff = 0;
    auto read = [&] { return indicators.ReadPositionTrail(atr, close, low, high, cutoff); };
    assert(read() && atr == 3.25 && close == 2021 && low == 2018 && high == 2022 && cutoff == 38700);
    assert(fixture.copies.size() == 1 && std::get<2>(fixture.copies[0]) == 1);
    fixture.rates_gap = true;
    assert(!read() && atr == 0 && cutoff == 0);
    fixture.rates_gap = false;
    fixture.move_m15_during_rates = true;
    assert(!read());
}

int main() {
    CheckSnapshot();
    CheckFailuresAndRetry();
    CheckLifecycle();
    CheckRegimeBoundariesAndInvalidation();
    CheckSetupHistory();
    CheckClosedBarSetups();
    CheckSetupClaims();
    CheckSignalScoring();
    CheckSignalGatesAndClaims();
    CheckFinalSignalAndAi();
    CheckSignalIdentity();
    CheckTradePlan();
    CheckPositionSizing();
    CheckPositionTrailInputs();
    return 0;
}
