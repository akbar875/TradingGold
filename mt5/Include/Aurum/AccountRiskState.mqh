#ifndef AURUM_ACCOUNT_RISK_STATE_MQH
#define AURUM_ACCOUNT_RISK_STATE_MQH

#include <Aurum/AccountRiskHistory.mqh>
#include <Aurum/Signals.mqh>

void AurumAddAccountRiskBlocks(const AurumAccountRiskResult &risk,AurumSignalResult &signal)
  {
   if(risk.daily!=RISK_ACCOUNT_READY)
      AurumAddSignalBlock(signal,EnumToString(risk.daily));
   if(risk.history!=RISK_ACCOUNT_READY)
      AurumAddSignalBlock(signal,EnumToString(risk.history));
   if(risk.entries!=RISK_ACCOUNT_READY)
      AurumAddSignalBlock(signal,EnumToString(risk.entries));
   if(risk.positions!=RISK_ACCOUNT_READY)
      AurumAddSignalBlock(signal,EnumToString(risk.positions));
   if(risk.cooldown!=RISK_ACCOUNT_READY)
      AurumAddSignalBlock(signal,EnumToString(risk.cooldown));
  }

#define AURUM_DAILY_RECORD_BYTES (6*sizeof(long)+3*sizeof(double))
#define AURUM_DAILY_LOCK_MARKER -1

AurumRiskStatus AurumReadDailyRisk(const int handle,const datetime day,const AurumRiskSettings &settings,
                                  const double equity,const bool can_capture,const int entries,
                                  bool &lock_pending)
  {
   ResetLastError();
   const ulong size=FileSize(handle);
   if(GetLastError()!=0)
      return RISK_BASELINE_UNAVAILABLE;
   AurumDailyRisk state;
   ZeroMemory(state);
   if(size==0)
     {
      if(!can_capture || !AurumPositiveNumber(equity) ||
         FileWriteLong(handle,(long)day)!=sizeof(long) ||
         FileWriteDouble(handle,equity)!=sizeof(double) ||
         FileWriteDouble(handle,equity)!=sizeof(double) ||
         FileWriteDouble(handle,settings.max_daily_loss_percent)!=sizeof(double) ||
         FileWriteLong(handle,settings.magic)!=sizeof(long) ||
         FileWriteLong(handle,settings.max_entries)!=sizeof(long) ||
         FileWriteLong(handle,settings.max_positions)!=sizeof(long) ||
         FileWriteLong(handle,settings.max_losses)!=sizeof(long) ||
         FileWriteLong(handle,settings.cooldown_minutes)!=sizeof(long))
         return RISK_BASELINE_UNAVAILABLE;
      FileFlush(handle);
      return GetLastError()==0 ? RISK_ACCOUNT_READY : RISK_BASELINE_UNAVAILABLE;
     }
   if(size<AURUM_DAILY_RECORD_BYTES || (size-AURUM_DAILY_RECORD_BYTES)%sizeof(long)!=0)
      return RISK_BASELINE_UNAVAILABLE;

   const long stored_day=FileReadLong(handle);
   state.baseline=FileReadDouble(handle);
   const double baseline_check=FileReadDouble(handle);
   const double stored_limit=FileReadDouble(handle);
   if(stored_day!=day || stored_limit!=settings.max_daily_loss_percent || baseline_check!=state.baseline ||
      FileReadLong(handle)!=settings.magic || FileReadLong(handle)!=settings.max_entries ||
      FileReadLong(handle)!=settings.max_positions || FileReadLong(handle)!=settings.max_losses ||
      FileReadLong(handle)!=settings.cooldown_minutes)
      return RISK_BASELINE_UNAVAILABLE;
   long stored_entries=0;
   for(ulong offset=AURUM_DAILY_RECORD_BYTES;offset<size;offset+=sizeof(long))
     {
      const long event=FileReadLong(handle);
      if(event==AURUM_DAILY_LOCK_MARKER && !state.locked)
         state.locked=true;
      else if(event>stored_entries && event<=2147483647)
         stored_entries=event;
      else
         return RISK_BASELINE_UNAVAILABLE;
     }
   if(GetLastError()!=0)
      return RISK_BASELINE_UNAVAILABLE;
   const bool was_locked=state.locked;
   state.locked=state.locked || lock_pending;
   const AurumRiskStatus status=AurumEvaluateDailyRisk(equity,settings.max_daily_loss_percent,state);
   if(status==DAILY_LOSS_LIMIT && !was_locked)
     {
      lock_pending=true;
      if(FileWriteLong(handle,AURUM_DAILY_LOCK_MARKER)!=sizeof(long))
         return RISK_BASELINE_UNAVAILABLE;
      FileFlush(handle);
      if(GetLastError()!=0)
         return RISK_BASELINE_UNAVAILABLE;
     }
   if(status==DAILY_LOSS_LIMIT)
      lock_pending=false;
   if(entries>=0 && entries<stored_entries)
      return RISK_HISTORY_UNAVAILABLE;
   if(entries>stored_entries)
     {
      if(FileWriteLong(handle,(long)entries)!=sizeof(long))
         return RISK_BASELINE_UNAVAILABLE;
      FileFlush(handle);
      if(GetLastError()!=0)
         return RISK_BASELINE_UNAVAILABLE;
     }
   return status;
  }

class AurumAccountRisk
  {
private:
   string scope;
   datetime clock;
   datetime history_at;
   AurumRiskHistory cached;
   datetime tester_day;
   AurumDailyRisk tester_daily;
   datetime lock_day;
   bool lock_pending;

public:
   void InvalidateHistory() { history_at=0; }

   void Read(const string symbol,const AurumRiskSettings &settings,const bool killed,
             AurumAccountRiskResult &result)
     {
      ZeroMemory(result);
      if(killed)
         result.daily=KILL_SWITCH;
      if(!AurumValidRiskSettings(settings))
        {
         result.history=RISK_SETTINGS_INVALID;
         return;
        }
      const long login=AccountInfoInteger(ACCOUNT_LOGIN);
      const string server=AccountInfoString(ACCOUNT_SERVER);
      const string key=AurumSignalScope(login,server,"ACCOUNT_RISK");
      const bool tester=(bool)MQLInfoInteger(MQL_TESTER);
      const datetime now=TimeCurrent(); // Server timestamp of the current OnTick event.
      const datetime day=now-now%86400;
      if(key=="" || day<=0 || (!tester && !TerminalInfoInteger(TERMINAL_CONNECTED)))
        {
         InvalidateHistory();
         result.history=RISK_ACCOUNT_UNAVAILABLE;
         return;
        }
      if(scope!=key)
        {
         scope=key;
         clock=0;
         tester_day=0;
         lock_day=0;
         lock_pending=false;
         InvalidateHistory();
        }
      if(now<clock)
        {
         InvalidateHistory();
         result.history=RISK_ACCOUNT_UNAVAILABLE;
         return;
        }
      clock=now;

      // Refresh after trade events, at a broker-day boundary, or within 30 seconds.
      const bool fresh=history_at>0 && history_at-history_at%86400==day && now-history_at<30;
      if(!fresh)
        {
         if(!AurumReadRiskHistory(symbol,settings,day,now,cached))
           {
            InvalidateHistory();
            result.history=RISK_HISTORY_UNAVAILABLE;
           }
         else
            history_at=now;
        }

      const double equity=AccountInfoDouble(ACCOUNT_EQUITY);
      if(AccountInfoInteger(ACCOUNT_LOGIN)!=login || AccountInfoString(ACCOUNT_SERVER)!=server)
        {
         InvalidateHistory();
         result.history=RISK_ACCOUNT_UNAVAILABLE;
         return;
        }
      // Bootstrap only from a current, reconciled snapshot, never from a cached absence of deals.
      if(lock_day!=day)
        {
         lock_day=day;
         lock_pending=false;
        }
      const bool can_capture=!lock_pending && !fresh && history_at==now && PositionsTotal()==cached.open_total &&
                             AurumCanCaptureBaseline(now,day,cached.deals_today,cached.open_total);
      AurumRiskStatus daily=RISK_BASELINE_UNAVAILABLE;
      if(tester)
        {
         if(tester_day!=day)
           {
            tester_day=day;
            ZeroMemory(tester_daily);
           }
         if(tester_daily.baseline==0 && can_capture && AurumPositiveNumber(equity))
            tester_daily.baseline=equity;
         daily=AurumEvaluateDailyRisk(equity,settings.max_daily_loss_percent,tester_daily);
        }
      else
        {
         const string path="Aurum_risk_v1_"+AurumSignalDigest(key)+"_"+IntegerToString(day)+".bin";
         // An exclusive common-file handle serializes charts and terminals on the same machine.
         if(can_capture || FileIsExist(path,FILE_COMMON))
           {
            const int handle=FileOpen(path,FILE_READ|FILE_WRITE|FILE_BIN|FILE_COMMON);
            if(handle!=INVALID_HANDLE)
              {
               daily=AurumReadDailyRisk(handle,day,settings,equity,can_capture,
                                       history_at>0 ? cached.entries_today : -1,lock_pending);
               FileClose(handle);
               if(daily==RISK_BASELINE_UNAVAILABLE || daily==RISK_HISTORY_UNAVAILABLE)
                  InvalidateHistory();
              }
            else
              {
               // This tick may have crossed the limit while the durable state could not be checked.
               InvalidateHistory();
              }
           }
        }

      if(!killed)
         result.daily=daily;
      if(history_at==0)
        {
         if(result.history==RISK_ACCOUNT_READY)
            result.history=RISK_HISTORY_UNAVAILABLE;
         return;
        }
      if(cached.cash_flow)
         result.history=RISK_CASH_FLOW;
      if(cached.entries_today>=settings.max_entries)
         result.entries=DAILY_ENTRY_LIMIT;
      if(cached.ownership_ambiguous)
         result.positions=POSITION_OWNERSHIP_AMBIGUOUS;
      else if(cached.open_on_symbol>=settings.max_positions ||
              (cached.open_on_symbol>0 && !cached.hedging))
         result.positions=POSITION_LIMIT;
      result.cooldown=AurumEvaluateCooldown(now,cached.cooldown_trigger,settings.cooldown_minutes);
     }
  };

#endif
