#ifndef AURUM_MARKET_SAFETY_TERMINAL_MQH
#define AURUM_MARKET_SAFETY_TERMINAL_MQH

#include <Aurum/MarketSafety.mqh>

#define AURUM_CALENDAR_REFRESH_MS 30000
#define AURUM_CALENDAR_MAX_AGE_MS 60000

string AurumBrokerSessionReason(const string symbol,const int weekday,const int second)
  {
   if(weekday<0 || weekday>6 || second<0 || second>=AURUM_DAY_SECONDS)
      return "SESSION_UNKNOWN";
   bool open=false;
   for(int back=0;back<2;++back)
     {
      const ENUM_DAY_OF_WEEK day=(ENUM_DAY_OF_WEEK)((weekday+7-back)%7);
      uint index=0;
      for(;index<64;++index)
        {
         datetime start=0,end=0;
         ResetLastError();
         if(!SymbolInfoSessionTrade(symbol,day,index,start,end))
           {
            const int error=GetLastError();
            if(error!=0 && error!=ERR_MARKET_SESSION_INDEX)
               return "SESSION_UNKNOWN";
            break;
           }
         if(!AurumBrokerSessionContains(start,end,second+back*AURUM_DAY_SECONDS,open))
            return "SESSION_UNKNOWN";
        }
      if(index==64)
         return "SESSION_UNKNOWN";
     }
   return open ? "" : "SESSION_CLOSED";
  }

class AurumTerminalCalendar
  {
private:
   datetime          m_events[];
   string            m_scope;
   datetime          m_checked;
   ulong             m_attempt;
   bool              m_attempted;
public:
                     AurumTerminalCalendar(): m_scope(""),m_checked(0),m_attempt(0),m_attempted(false) {}

   void              Invalidate()
     {
      m_scope="";
      m_checked=0;
      m_attempted=false;
     }

   void              Refresh(const string scope,const datetime now,const AurumMarketSettings &settings)
     {
      if(scope=="" || now<=AURUM_DAY_SECONDS || !TerminalInfoInteger(TERMINAL_CONNECTED))
        {
         Invalidate();
         return;
        }
      const ulong stamp=GetTickCount64();
      if(m_attempted && scope==m_scope && stamp-m_attempt<AURUM_CALENDAR_REFRESH_MS &&
         (m_checked==0 || AurumNewsClockFresh(m_checked,now,stamp-m_attempt,AURUM_CALENDAR_MAX_AGE_MS)))
         return;
      m_scope=scope;
      m_attempt=stamp;
      m_attempted=true;
      m_checked=0;

      // Include full days for all-day or tentative USD releases, including at midnight.
      const datetime earliest=now-settings.news_after*60;
      const datetime latest=now+settings.news_before*60+AURUM_CALENDAR_MAX_AGE_MS/1000+2;
      const datetime from=earliest-earliest%AURUM_DAY_SECONDS;
      const datetime until=latest-latest%AURUM_DAY_SECONDS+AURUM_DAY_SECONDS;
      MqlCalendarValue values[];
      ResetLastError();
      const int count=CalendarValueHistory(values,from,until,NULL,"USD");
      if(count<0 || GetLastError()!=0 || count>ArraySize(values) || ArrayResize(m_events,count)!=count)
         return;
      if(count==0)
        {
         // A successful empty window also needs evidence of an available USD catalog.
         MqlCalendarEvent catalog[];
         ResetLastError();
         if(CalendarEventByCurrency("USD",catalog)<=0 || GetLastError()!=0)
            return;
        }
      int events=0;
      for(int index=0;index<count;++index)
        {
         const datetime event_time=values[index].time;
         if(event_time<from || event_time>until || values[index].event_id==0)
            return;
         if(event_time==until)
            continue;
         MqlCalendarEvent event;
         ResetLastError();
         if(!CalendarEventById(values[index].event_id,event) || GetLastError()!=0 ||
            event.id!=values[index].event_id)
            return;
         if(event.importance<=CALENDAR_IMPORTANCE_NONE || event.importance>CALENDAR_IMPORTANCE_HIGH)
            return;
         if(event.importance!=CALENDAR_IMPORTANCE_HIGH)
            continue;
         if(event.time_mode!=CALENDAR_TIMEMODE_DATETIME)
            return;
         m_events[events++]=event_time;
        }
      if(ArrayResize(m_events,events)==events &&
         AurumNewsClockFresh(now,TimeTradeServer(),GetTickCount64()-stamp,AURUM_CALENDAR_MAX_AGE_MS))
         m_checked=now;
     }

   AurumNewsStatus   Read(const string scope,const datetime now,const AurumMarketSettings &settings)
     {
      if(scope=="" || scope!=m_scope || !TerminalInfoInteger(TERMINAL_CONNECTED) ||
         !AurumNewsClockFresh(m_checked,now,GetTickCount64()-m_attempt,AURUM_CALENDAR_MAX_AGE_MS))
         return AURUM_NEWS_UNKNOWN;
      for(int index=0;index<ArraySize(m_events);++index)
         if(AurumNewsWindowContains(m_events[index],now,settings))
            return AURUM_NEWS_BLOCKED;
      return AURUM_NEWS_CLEAR;
     }
  };

#endif
