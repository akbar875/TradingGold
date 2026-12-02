#ifndef AURUM_MARKET_SAFETY_MQH
#define AURUM_MARKET_SAFETY_MQH

#include <Aurum/Indicators.mqh>

#define AURUM_DAY_SECONDS 86400

enum AurumNewsStatus
  {
   AURUM_NEWS_UNKNOWN,
   AURUM_NEWS_CLEAR,
   AURUM_NEWS_BLOCKED
  };

struct AurumMarketSettings
  {
   int session_start;
   int session_end;
   int rollover_minute;
   int rollover_before;
   int rollover_after;
   int news_before;
   int news_after;
  };

struct AurumMarketSafety
  {
   string spread_reason;
   string session_reason;
   AurumNewsStatus news;
  };

bool AurumValidMarketSettings(const AurumMarketSettings &settings)
  {
   return settings.session_start>=0 && settings.session_start<1440 &&
          settings.session_end>=0 && settings.session_end<=1440 &&
          settings.session_start!=settings.session_end &&
          settings.rollover_minute>=0 && settings.rollover_minute<1440 &&
          settings.rollover_before>=0 && settings.rollover_before<=720 &&
          settings.rollover_after>=0 && settings.rollover_after<=720 &&
          settings.rollover_before+settings.rollover_after<1440 &&
          settings.news_before>=0 && settings.news_before<=1440 &&
          settings.news_after>=0 && settings.news_after<=1440;
  }

string AurumEntrySessionReason(const AurumMarketSettings &settings,const int second)
  {
   if(!AurumValidMarketSettings(settings) || second<0 || second>=AURUM_DAY_SECONDS)
      return "SESSION_UNKNOWN";
   const int since_rollover=(second+AURUM_DAY_SECONDS-settings.rollover_minute*60)%AURUM_DAY_SECONDS;
   if(since_rollover<settings.rollover_after*60 ||
      since_rollover>=AURUM_DAY_SECONDS-settings.rollover_before*60)
      return "ROLLOVER_BLOCK";
   const int start=settings.session_start*60;
   const int end=settings.session_end*60;
   const bool active=start<end ? second>=start && second<end : second>=start || second<end;
   return active ? "" : "SESSION_INACTIVE";
  }

// Broker session endpoints are seconds since midnight and can extend into the next day.
bool AurumBrokerSessionContains(const long start,const long end,const int second,bool &open)
  {
   if(start<0 || start>=AURUM_DAY_SECONDS || end<=start || end>start+AURUM_DAY_SECONDS)
      return false;
   open=open || (second>=start && second<end);
   return true;
  }

string AurumEntrySpreadReason(const double bid,const double ask,const double prior_atr,
                              const double max_ratio,const datetime quote_time,const datetime now,
                              const int max_age)
  {
   if(quote_time<=0 || now<quote_time || max_age<=0 || now-quote_time>=max_age ||
      !AurumPositiveNumber(bid) || !AurumPositiveNumber(ask) || ask<=bid ||
      !AurumPositiveNumber(prior_atr) || !AurumPositiveNumber(max_ratio))
      return "SPREAD_QUOTE_INVALID";
   const double ratio=(ask-bid)/prior_atr;
   if(!AurumPositiveNumber(ratio))
      return "SPREAD_QUOTE_INVALID";
   return ratio>=max_ratio ? "REGIME_SPREAD_TOO_WIDE" : "";
  }

string AurumRequiredNewsReason(const bool required,const AurumNewsStatus status)
  {
   if(!required || status==AURUM_NEWS_CLEAR)
      return "";
   return status==AURUM_NEWS_BLOCKED ? "NEWS_BLOCK" : "NEWS_UNKNOWN";
  }

string AurumMarketEntryBlock(const AurumMarketSafety &market,const bool require_news)
  {
   if(market.spread_reason!="")
      return market.spread_reason;
   if(market.session_reason!="")
      return market.session_reason;
   return AurumRequiredNewsReason(require_news,market.news);
  }

bool AurumNewsWindowContains(const datetime event_time,const datetime now,const AurumMarketSettings &settings)
  {
   const long delta=event_time-now;
   return delta>=-settings.news_after*60 && delta<=settings.news_before*60;
  }

bool AurumNewsEventBlocks(const datetime event_time,const datetime known_at,const datetime now,
                          const bool usd,const bool high_impact,const AurumMarketSettings &settings)
  {
   return usd && high_impact && event_time>0 && known_at>0 && now>=known_at &&
          AurumNewsWindowContains(event_time,now,settings);
  }

bool AurumNewsClockFresh(const datetime fetched,const datetime now,const ulong age_ms,const ulong max_age_ms)
  {
   if(fetched<=0 || now<fetched || age_ms>max_age_ms || now-fetched>(long)(max_age_ms/1000)+2)
      return false;
   const long skew=(now-fetched)*1000-(long)age_ms;
   return skew>=-2000 && skew<=2000;
  }

// A synthetic schedule for Strategy Tester. Times are broker wall-clock timestamps.
// Coverage is 2025-01-14 00:00 through 2025-01-16 00:00, exclusive.
AurumNewsStatus AurumReplayTesterNews(const bool enabled,const datetime now,const AurumMarketSettings &settings)
  {
   const datetime coverage_start=1736812800;
   const datetime coverage_end=1736985600;
   const datetime event_time=1736865000; // 2025-01-14 14:30, USD high impact.
   const datetime known_at=1736862300;   // Scheduled from 13:45 in this fixture.
   if(!enabled || !AurumValidMarketSettings(settings) ||
      now<coverage_start+settings.news_after*60 || now>=coverage_end-settings.news_before*60)
      return AURUM_NEWS_UNKNOWN;
   if(AurumNewsEventBlocks(event_time,known_at,now,true,true,settings) ||
      AurumNewsEventBlocks(event_time+86400,known_at,now,true,false,settings) ||
      AurumNewsEventBlocks(event_time+86400,known_at,now,false,true,settings))
      return AURUM_NEWS_BLOCKED;
   return AURUM_NEWS_CLEAR;
  }

#endif
