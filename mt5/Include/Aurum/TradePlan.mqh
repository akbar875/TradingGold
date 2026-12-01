#ifndef AURUM_TRADE_PLAN_MQH
#define AURUM_TRADE_PLAN_MQH

#include <Aurum/Setups.mqh>

enum AurumPlanStatus
  {
   PLAN_NOT_EVALUATED,
   PLAN_INPUT_INVALID,
   PLAN_QUOTE_STALE,
   PLAN_ENTRY_OUTSIDE_ZONE,
   PLAN_BROKER_DATA_INVALID,
   PLAN_STOP_DISTANCE,
   BROKER_STOP_INVALID,
   PLAN_RR_TOO_LOW,
   PLAN_VALID
  };

struct AurumPlanSettings
  {
   double stop_buffer_atr;
   double min_rr;
   double round_trip_cost_price;
   int max_quote_age_seconds;
  };

struct AurumPlanBroker
  {
   double point;
   double tick_size;
   long stops_points;
   long freeze_points;
  };

struct AurumTradePlan
  {
   datetime expires_at;
   double entry;
   double zone_low;
   double zone_high;
   double stop_loss;
   double take_profit;
   double obstacle_close_price; // Zero when no confirmed pivot stands ahead.
   double spread;
   double round_trip_cost_price;
   double net_rr;
  };

bool AurumValidPlanSettings(const AurumPlanSettings &settings)
  {
   return AurumPositiveNumber(settings.stop_buffer_atr) && AurumPositiveNumber(settings.min_rr) &&
          settings.min_rr>=2.0 && settings.round_trip_cost_price>=0 &&
          settings.round_trip_cost_price!=EMPTY_VALUE && MathIsValidNumber(settings.round_trip_cost_price) &&
          settings.max_quote_age_seconds>0 && settings.max_quote_age_seconds<=PeriodSeconds(PERIOD_M15);
  }

// Round in directional coordinates. Snap values already on the grid within floating-point error.
double AurumPlanGrid(const double price,const double tick_size,const bool round_up)
  {
   const double ticks=price/tick_size;
   const double tolerance=4.0*DBL_EPSILON*MathMax(1.0,MathAbs(ticks));
   if(!MathIsValidNumber(ticks) || tolerance>=0.125)
      return 0;
   const double nearest=MathRound(ticks);
   if(MathAbs(ticks-nearest)<=tolerance)
      return nearest*tick_size;
   return (round_up ? MathCeil(ticks) : MathFloor(ticks))*tick_size;
  }

double AurumPlanObstacle(const AurumSetupHistory &history,const int side)
  {
   const double closed_price=side*history.bars[history.count-1].close;
   double obstacle=0;
   for(int index=1;index<history.count-1;++index)
     {
      const double level=AurumForwardExtreme(history.bars[index],side);
      if(level>closed_price && level>AurumForwardExtreme(history.bars[index-1],side) &&
         level>AurumForwardExtreme(history.bars[index+1],side) && (obstacle==0 || level<obstacle))
         obstacle=level;
     }
   return obstacle;
  }

AurumPlanStatus AurumEvaluateTradePlan(const AurumIndicatorSnapshot &snapshot,const AurumSetupResult &setup,
                                      const AurumSetupHistory &history,const AurumSetupSettings &setup_settings,
                                      const AurumPlanSettings &settings,const AurumPlanBroker &broker,
                                      const MqlTick &quote,const datetime now,AurumTradePlan &result,
                                      const int deviation_points=0)
  {
   ZeroMemory(result);
   const int seconds=PeriodSeconds(PERIOD_M15);
   if(!AurumValidPlanSettings(settings) || !AurumValidSetupSettings(setup_settings) ||
      !AurumPositiveNumber(snapshot.prior_atr_mean) || snapshot.m15_open<=0 ||
      snapshot.decision_time-snapshot.m15_open!=seconds || setup.bar_time!=snapshot.m15_open ||
      setup.reason!=SETUP_CONFIRMED || (setup.action!=SETUP_BUY && setup.action!=SETUP_SELL) ||
      (setup.kind!=TREND_PULLBACK && setup.kind!=BREAKOUT_RETEST) ||
      !AurumPositiveNumber(setup.key_level) || !AurumPositiveNumber(setup.invalidation) ||
      history.count!=setup_settings.key_lookback+setup_settings.max_retest_bars+2)
      return PLAN_INPUT_INVALID;
   for(int index=0;index<history.count;++index)
      if(history.bars[index].time!=snapshot.decision_time-(history.count-index)*seconds ||
         !AurumValidOhlc(history.bars[index]))
         return PLAN_INPUT_INVALID;

   if(deviation_points<0 || !AurumPositiveNumber(quote.bid) || !AurumPositiveNumber(quote.ask) || quote.ask<quote.bid)
      return PLAN_INPUT_INVALID;
   const datetime bar_expiry=snapshot.decision_time+seconds;
   if(quote.time<snapshot.decision_time || now<quote.time || now>=bar_expiry ||
      now-quote.time>=settings.max_quote_age_seconds)
      return PLAN_QUOTE_STALE;
   if(!AurumPositiveNumber(broker.point) || !AurumPositiveNumber(broker.tick_size) ||
      broker.stops_points<0 || broker.freeze_points<0)
      return PLAN_BROKER_DATA_INVALID;

   const int side=setup.action==SETUP_BUY ? 1 : -1;
   const double spread=quote.ask-quote.bid;
   const double entry=side>0 ? quote.ask : -quote.bid;
   const double close_price=side>0 ? quote.bid : -quote.ask;
   const double bid_price=side*quote.bid;
   const double invalidation=side*setup.invalidation;
   const double level=side*setup.key_level;
   const double atr=snapshot.prior_atr_mean;
   const double zone=setup_settings.zone_atr*atr;
   const double chase=setup_settings.max_chase_atr*atr;
   const double max_stop=setup_settings.max_stop_atr*atr;
   const double buffer=settings.stop_buffer_atr*atr;
   if(!AurumPositiveNumber(zone) || !AurumPositiveNumber(chase) ||
      !AurumPositiveNumber(max_stop) || !AurumPositiveNumber(buffer))
      return PLAN_INPUT_INVALID;
   const double zone_start=MathMax(level-zone,invalidation)+(side>0 ? spread : 0);
   const double zone_end=level+chase;
   const double adverse_entry=entry+deviation_points*broker.point;
   if(!MathIsValidNumber(adverse_entry) || entry<zone_start || adverse_entry>zone_end || bid_price<=invalidation)
      return PLAN_ENTRY_OUTSIDE_ZONE;
   if(!AurumPositiveNumber(side*zone_start) || !AurumPositiveNumber(side*zone_end))
      return PLAN_INPUT_INVALID;

   // The chart is Bid-based. For SELL, translate structural exits to the estimated Ask side.
   const double exit_offset=side>0 ? 0 : -spread;
   const double stop=AurumPlanGrid(invalidation+exit_offset-buffer,broker.tick_size,false);
   const double risk=adverse_entry-stop;
   const double epsilon=8.0*DBL_EPSILON*MathMax(quote.ask,MathAbs(stop));
   if(!AurumPositiveNumber(side*stop) || risk<=epsilon || risk>max_stop+epsilon)
      return PLAN_STOP_DISTANCE;
   const double stops_distance=(double)broker.stops_points*broker.point;
   const double freeze_distance=(double)broker.freeze_points*broker.point;
   if(!MathIsValidNumber(stops_distance) || !MathIsValidNumber(freeze_distance))
      return PLAN_BROKER_DATA_INVALID;
   const double stop_gap=close_price-stop;
   if(stop_gap<=epsilon || stop_gap+epsilon<stops_distance ||
      (broker.freeze_points>0 && stop_gap<=freeze_distance+epsilon))
      return BROKER_STOP_INVALID;

   const double cost=settings.round_trip_cost_price;
   const double net_risk=risk+cost;
   const double required_reward=settings.min_rr*net_risk;
   const double target=AurumPlanGrid(adverse_entry+required_reward+cost,broker.tick_size,true);
   if(!AurumPositiveNumber(side*target) || !AurumPositiveNumber(required_reward) ||
      target-adverse_entry-cost+epsilon<required_reward)
      return PLAN_RR_TOO_LOW;
   const double pivot=AurumPlanObstacle(history,side);
   const double obstacle=pivot==0 ? 0 : pivot+exit_offset;
   if(pivot!=0 && (!AurumPositiveNumber(side*obstacle) || target>=obstacle-epsilon))
      return PLAN_RR_TOO_LOW;
   const double target_gap=target-close_price;
   if(target_gap<=epsilon || target_gap+epsilon<stops_distance ||
      (broker.freeze_points>0 && target_gap<=freeze_distance+epsilon))
      return BROKER_STOP_INVALID;

   result.expires_at=quote.time+settings.max_quote_age_seconds;
   if(result.expires_at>bar_expiry)
      result.expires_at=bar_expiry;
   result.entry=side*entry;
   result.zone_low=MathMin(side*zone_start,side*zone_end);
   result.zone_high=MathMax(side*zone_start,side*zone_end);
   result.stop_loss=side*stop;
   result.take_profit=side*target;
   result.obstacle_close_price=side*obstacle;
   result.spread=spread;
   result.round_trip_cost_price=cost;
   result.net_rr=(target-adverse_entry-cost)/net_risk;
   return PLAN_VALID;
  }

#endif
