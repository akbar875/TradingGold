#ifndef AURUM_ACCOUNT_RISK_MQH
#define AURUM_ACCOUNT_RISK_MQH

#include <Aurum/Indicators.mqh>

enum AurumRiskStatus
  {
   RISK_ACCOUNT_READY,
   RISK_SETTINGS_INVALID,
   RISK_ACCOUNT_UNAVAILABLE,
   RISK_BASELINE_UNAVAILABLE,
   RISK_HISTORY_UNAVAILABLE,
   RISK_CASH_FLOW,
   DAILY_LOSS_LIMIT,
   DAILY_ENTRY_LIMIT,
   POSITION_LIMIT,
   POSITION_OWNERSHIP_AMBIGUOUS,
   LOSS_COOLDOWN,
   KILL_SWITCH
  };

struct AurumRiskSettings
  {
   double max_daily_loss_percent;
   int max_entries;
   int max_positions;
   int max_losses;
   int cooldown_minutes;
   long magic;
  };

struct AurumDailyRisk
  {
   double baseline;
   bool locked;
  };

struct AurumAccountRiskResult
  {
   AurumRiskStatus daily;
   AurumRiskStatus history;
   AurumRiskStatus positions;
   AurumRiskStatus entries;
   AurumRiskStatus cooldown;
  };

bool AurumValidRiskSettings(const AurumRiskSettings &settings)
  {
   return AurumPositiveNumber(settings.max_daily_loss_percent) && settings.max_daily_loss_percent<=100 &&
          settings.max_entries>0 && settings.max_positions>0 && settings.max_losses>0 &&
          settings.cooldown_minutes>0 && settings.magic>0;
  }

bool AurumRiskNumber(const double value)
  {
   return MathIsValidNumber(value) && value!=EMPTY_VALUE && value!=-EMPTY_VALUE;
  }

bool AurumCanCaptureBaseline(const datetime now,const datetime day,const int account_deals_today,
                             const int open_positions)
  {
   return day>0 && now>=day && now-day<86400 && account_deals_today==0 && open_positions>=0 &&
          (now==day || open_positions==0);
  }

AurumRiskStatus AurumEvaluateDailyRisk(const double equity,const double max_loss,AurumDailyRisk &state)
  {
   if(!AurumPositiveNumber(state.baseline) || !AurumRiskNumber(equity) ||
      !AurumPositiveNumber(max_loss) || max_loss>100)
      return RISK_BASELINE_UNAVAILABLE;

   // Compare in account currency so exact threshold values are inclusive.
   state.locked=state.locked || equity<=state.baseline*(1.0-max_loss/100.0);
   return state.locked ? DAILY_LOSS_LIMIT : RISK_ACCOUNT_READY;
  }

AurumRiskStatus AurumEvaluateCooldown(const datetime now,const datetime last_trigger,const int minutes)
  {
   if(now<=0 || last_trigger>now || last_trigger<0 || minutes<=0)
      return RISK_HISTORY_UNAVAILABLE;
   if(last_trigger>0 && now-last_trigger<(long)minutes*60)
      return LOSS_COOLDOWN;
   return RISK_ACCOUNT_READY;
  }

struct AurumRiskPosition
  {
   bool owned_opening;
   bool foreign_opening;
   bool invalid;
   bool active;
   double net;
   double remaining;
   double opened;
   int side;
   long close_msc;
   ulong close_deal;
  };

void AurumApplyRiskFill(AurumRiskPosition &position,const bool opening,const bool closing,
                        const bool owned,const int side,const double volume,const double net,
                        const long time_msc,const ulong deal)
  {
   const double tolerance=16.0*DBL_EPSILON*MathMax(position.opened,volume);
   if(opening)
     {
      position.owned_opening=position.owned_opening || owned;
      position.foreign_opening=position.foreign_opening || !owned;
      if(position.close_deal!=0 || (position.side!=0 && position.side!=side))
         position.invalid=true;
      position.side=side;
      position.remaining+=volume;
      position.opened+=volume;
     }
   else if(closing)
     {
      if(position.side!=-side || volume-position.remaining>tolerance || position.close_deal!=0)
         position.invalid=true;
      position.remaining-=volume;
      if(MathAbs(position.remaining)<=tolerance)
        {
         position.remaining=0;
         position.close_msc=time_msc;
         position.close_deal=deal;
        }
     }
   else
     {
      // Netting reversals and unsupported fills cannot be assigned a trade P/L safely.
      position.owned_opening=position.owned_opening || owned;
      position.invalid=true;
     }
   position.net+=net;
   if(!AurumRiskNumber(position.net) || !AurumRiskNumber(position.remaining) ||
      !AurumRiskNumber(position.opened))
      position.invalid=true;
  }

#endif
