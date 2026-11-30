#ifndef AURUM_POSITION_SIZING_MQH
#define AURUM_POSITION_SIZING_MQH

#include <Aurum/TradePlan.mqh>

enum AurumSizingStatus
  {
   SIZING_NOT_EVALUATED,
   SIZING_INPUT_INVALID,
   SIZING_ACCOUNT_INVALID,
   SIZING_VOLUME_INVALID,
   LEVERAGE_MISMATCH,
   RISK_TOO_HIGH,
   RISK_CALC_FAILED,
   MARGIN_CALC_FAILED,
   INSUFFICIENT_MARGIN,
   SIZING_VALID
  };

struct AurumSizingSettings
  {
   double risk_percent;
   double max_lot;
   double max_margin_percent;
   bool require_leverage_2000;
  };

struct AurumSizingAccount
  {
   double equity;
   double free_margin;
   long leverage;
  };

struct AurumVolumeRules
  {
   double minimum;
   double step;
   double maximum;
  };

struct AurumPositionSize
  {
   double volume;
   double risk_budget;
   double estimated_loss;
   double margin_budget;
   double estimated_margin;
   double adverse_entry;
  };

bool AurumValidSizingSettings(const AurumSizingSettings &settings)
  {
   return AurumPositiveNumber(settings.risk_percent) && settings.risk_percent<=100 &&
          AurumPositiveNumber(settings.max_lot) &&
          AurumPositiveNumber(settings.max_margin_percent) && settings.max_margin_percent<=100;
  };

AurumSizingStatus AurumEvaluatePositionSize(const string symbol,const AurumSetupAction side,
                                            const AurumTradePlan &plan,const datetime now,
                                            const AurumSizingSettings &settings,const AurumSizingAccount &account,
                                            const AurumVolumeRules &volume_rules,AurumPositionSize &result)
  {
   ZeroMemory(result);
   if(symbol=="" || (side!=SETUP_BUY && side!=SETUP_SELL) || !AurumValidSizingSettings(settings) ||
      now<=0 || now>=plan.expires_at ||
      !AurumPositiveNumber(plan.entry) || !AurumPositiveNumber(plan.zone_low) ||
      !AurumPositiveNumber(plan.zone_high) || !AurumPositiveNumber(plan.stop_loss) ||
      plan.entry<plan.zone_low || plan.entry>plan.zone_high ||
      !MathIsValidNumber(plan.round_trip_cost_price) || plan.round_trip_cost_price==EMPTY_VALUE ||
      plan.round_trip_cost_price<0)
      return SIZING_INPUT_INVALID;

   const bool buy=side==SETUP_BUY;
   if(buy ? plan.stop_loss>=plan.entry : plan.stop_loss<=plan.entry)
      return SIZING_INPUT_INVALID;
   const double adverse_entry=buy ? plan.zone_high : plan.zone_low;
   // The approved prices already reflect spread. Apply only the extra round-trip cost here.
   const double adverse_exit=plan.stop_loss+(buy ? -plan.round_trip_cost_price : plan.round_trip_cost_price);
   if(!AurumPositiveNumber(adverse_exit))
      return SIZING_INPUT_INVALID;

   if(!AurumPositiveNumber(account.equity) || !MathIsValidNumber(account.free_margin) ||
      account.free_margin==EMPTY_VALUE || account.leverage<=0)
      return SIZING_ACCOUNT_INVALID;
   if(settings.require_leverage_2000 && account.leverage!=2000)
      return LEVERAGE_MISMATCH;
   if(account.free_margin<=0)
      return INSUFFICIENT_MARGIN;

   if(!AurumPositiveNumber(volume_rules.minimum) || !AurumPositiveNumber(volume_rules.step) ||
      !AurumPositiveNumber(volume_rules.maximum) || volume_rules.minimum>volume_rules.maximum)
      return SIZING_VOLUME_INVALID;
   const double grid_min=AurumPlanGrid(volume_rules.minimum,volume_rules.step,false);
   if(!AurumPositiveNumber(grid_min) ||
      MathAbs(grid_min-volume_rules.minimum)>4.0*DBL_EPSILON*volume_rules.minimum)
      return SIZING_VOLUME_INVALID;
   const double volume_cap=MathMin(settings.max_lot,volume_rules.maximum);
   if(volume_cap<volume_rules.minimum)
      return SIZING_VOLUME_INVALID;

   const double risk_budget=account.equity*(settings.risk_percent/100.0);
   const double margin_budget=account.free_margin*(settings.max_margin_percent/100.0);
   if(!AurumPositiveNumber(risk_budget) || !AurumPositiveNumber(margin_budget))
      return SIZING_ACCOUNT_INVALID;

   const ENUM_ORDER_TYPE order_type=buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double profit=0;
   if(!OrderCalcProfit(order_type,symbol,volume_rules.minimum,adverse_entry,adverse_exit,profit) ||
      !AurumPositiveNumber(-profit))
      return RISK_CALC_FAILED;
   const double min_loss=-profit;
   if(min_loss>risk_budget)
      return RISK_TOO_HIGH;

   const double estimated_volume=volume_rules.minimum*(risk_budget/min_loss);
   const double grid_volume=AurumPlanGrid(MathMin(volume_cap,estimated_volume),volume_rules.step,false);
   if(!AurumPositiveNumber(grid_volume))
      return SIZING_VOLUME_INVALID;
   // Preserve a valid broker minimum and tolerate only representation error at a cap.
   const double volume=MathMax(volume_rules.minimum,grid_volume);
   if(volume-volume_cap>4.0*DBL_EPSILON*volume_cap)
      return SIZING_VOLUME_INVALID;
   if(volume!=volume_rules.minimum)
     {
      profit=0;
      if(!OrderCalcProfit(order_type,symbol,volume,adverse_entry,adverse_exit,profit) ||
         !AurumPositiveNumber(-profit))
         return RISK_CALC_FAILED;
      if(-profit>risk_budget)
         return RISK_TOO_HIGH;
     }

   double margin=0;
   if(!OrderCalcMargin(order_type,symbol,volume,plan.entry,margin) || !AurumPositiveNumber(margin))
      return MARGIN_CALC_FAILED;
   if(margin>margin_budget)
      return INSUFFICIENT_MARGIN;

   result.volume=volume;
   result.risk_budget=risk_budget;
   result.estimated_loss=-profit;
   result.margin_budget=margin_budget;
   result.estimated_margin=margin;
   result.adverse_entry=adverse_entry;
   return SIZING_VALID;
  }

#endif
