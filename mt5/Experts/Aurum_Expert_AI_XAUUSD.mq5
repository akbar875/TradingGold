#property strict
#property version "3.00"
#property description "Diagnostik sinyal closed-bar, rencana harga dan ukuran posisi."

#include <Aurum/Status.mqh>
#include <Aurum/Signals.mqh>
#include <Aurum/PositionSizing.mqh>
#include <Aurum/AccountRiskState.mqh>

input bool InpSignalOnly = true;
input bool InpEnableAutoTrade = false;
input bool InpDemoOnly = true;
input bool InpRequireLeverage2000 = true;
input bool InpRequireAI = false;
input bool InpRequireNewsFilter = true;
input bool InpEmergencyKillSwitch = false;
input double InpRiskPercentPerTrade = 0.25;
input double InpMaxLot = 0.05;
input double InpMaxMarginUseOfFreeMarginPercent = 15.0;
input double InpMaxDailyLossPercent = 2.0;
input int InpMaxEntriesPerDay = 3;
input int InpMaxOpenPositionsPerSymbol = 1;
input int InpMaxConsecutiveLosses = 3;
input int InpLossCooldownMinutes = 60;
input long InpRiskMagic = 260013;
input int InpEmaM15Fast = 20;
input int InpEmaM15Slow = 50;
input int InpEmaH1Fast = 50;
input int InpEmaH1Slow = 200;
input int InpRsiPeriod = 14;
input int InpMacdFast = 12;
input int InpMacdSlow = 26;
input int InpMacdSignal = 9;
input int InpAdxPeriod = 14;
input int InpAtrPeriod = 14;
input int InpEmaH4Fast = 50;
input int InpEmaH4Slow = 200;
input double InpRegimeMinTrendAdx = 25.0;
input double InpRegimeAtrSpikeRatio = 2.0;
input double InpRegimeMaxSpreadAtrRatio = 0.25;
input double InpRegimeMaxRangeAtrRatio = 4.0;
input int InpSetupKeyLookback = 12;
input int InpSetupMaxRetestBars = 3;
input double InpSetupZoneAtr = 0.30;
input double InpSetupMinBreakoutBodyRatio = 0.60;
input double InpSetupMaxChaseAtr = 1.50;
input double InpSetupMaxStopAtr = 3.00;
input double InpPlanStopBufferAtr = 0.20;
input double InpPlanMinRR = 2.0;
input double InpPlanRoundTripCostPrice = 0.0;
input int InpPlanMaxQuoteAgeSeconds = 30;

AurumIndicators Indicators;
AurumRegimeSettings RegimeSettings;
AurumSetupSettings SetupSettings;
AurumPlanSettings PlanSettings;
AurumSizingSettings SizingSettings;
AurumRiskSettings RiskSettings;
AurumAccountRisk AccountRisk;
string SetupClaimPath;
datetime LastSetupClaim;

int OnInit()
  {
   if(!InpSignalOnly || InpEnableAutoTrade || !InpDemoOnly)
     {
      Print("EXECUTION_NOT_IMPLEMENTED: gunakan preset Signal_Only.");
      return INIT_PARAMETERS_INCORRECT;
     }
   SizingSettings.risk_percent=InpRiskPercentPerTrade;
   SizingSettings.max_lot=InpMaxLot;
   SizingSettings.max_margin_percent=InpMaxMarginUseOfFreeMarginPercent;
   SizingSettings.require_leverage_2000=InpRequireLeverage2000;
   if(!AurumValidSizingSettings(SizingSettings))
     {
      Print("SIZING_SETTINGS_INVALID");
      return INIT_PARAMETERS_INCORRECT;
     }
   RiskSettings.max_daily_loss_percent=InpMaxDailyLossPercent;
   RiskSettings.max_entries=InpMaxEntriesPerDay;
   RiskSettings.max_positions=InpMaxOpenPositionsPerSymbol;
   RiskSettings.max_losses=InpMaxConsecutiveLosses;
   RiskSettings.cooldown_minutes=InpLossCooldownMinutes;
   RiskSettings.magic=InpRiskMagic;
   if(!AurumValidRiskSettings(RiskSettings))
     {
      Print("RISK_SETTINGS_INVALID");
      return INIT_PARAMETERS_INCORRECT;
     }

   AurumIndicatorPeriods periods;
   periods.ema_m15_fast=InpEmaM15Fast;
   periods.ema_m15_slow=InpEmaM15Slow;
   periods.ema_h1_fast=InpEmaH1Fast;
   periods.ema_h1_slow=InpEmaH1Slow;
   periods.rsi=InpRsiPeriod;
   periods.macd_fast=InpMacdFast;
   periods.macd_slow=InpMacdSlow;
   periods.macd_signal=InpMacdSignal;
   periods.adx=InpAdxPeriod;
   periods.atr=InpAtrPeriod;
   periods.ema_h4_fast=InpEmaH4Fast;
   periods.ema_h4_slow=InpEmaH4Slow;
   RegimeSettings.min_trend_adx=InpRegimeMinTrendAdx;
   RegimeSettings.atr_spike_ratio=InpRegimeAtrSpikeRatio;
   RegimeSettings.max_spread_atr_ratio=InpRegimeMaxSpreadAtrRatio;
   RegimeSettings.max_range_atr_ratio=InpRegimeMaxRangeAtrRatio;
   if(!AurumValidRegimeSettings(RegimeSettings))
     {
      Print("REGIME_SETTINGS_INVALID: periksa ambang ADX, ATR, spread dan range.");
      return INIT_PARAMETERS_INCORRECT;
     }
   SetupSettings.key_lookback=InpSetupKeyLookback;
   SetupSettings.max_retest_bars=InpSetupMaxRetestBars;
   SetupSettings.zone_atr=InpSetupZoneAtr;
   SetupSettings.min_breakout_body_ratio=InpSetupMinBreakoutBodyRatio;
   SetupSettings.max_chase_atr=InpSetupMaxChaseAtr;
   SetupSettings.max_stop_atr=InpSetupMaxStopAtr;
   if(!AurumValidSetupSettings(SetupSettings))
     {
      Print("SETUP_SETTINGS_INVALID");
      return INIT_PARAMETERS_INCORRECT;
     }
   PlanSettings.stop_buffer_atr=InpPlanStopBufferAtr;
   PlanSettings.min_rr=InpPlanMinRR;
   PlanSettings.round_trip_cost_price=InpPlanRoundTripCostPrice;
   PlanSettings.max_quote_age_seconds=InpPlanMaxQuoteAgeSeconds;
   if(!AurumValidPlanSettings(PlanSettings))
     {
      Print("PLAN_SETTINGS_INVALID");
      return INIT_PARAMETERS_INCORRECT;
     }
   if(!AurumValidIndicatorPeriods(periods))
     {
      Print("INDICATOR_PERIOD_INVALID: gunakan periode positif dan fast < slow.");
      return INIT_PARAMETERS_INCORRECT;
     }
   if(!Indicators.Create(_Symbol,periods))
     {
      Print("INDICATOR_HANDLE_FAILED: inisialisasi indikator gagal untuk ",_Symbol);
      return INIT_FAILED;
     }
   SetupClaimPath="";
   LastSetupClaim=0;
   Comment("Aurum v3 foundation\n",InpEmergencyKillSwitch ? "WAIT | KILL_SWITCH" : AurumFoundationStatus());
   return INIT_SUCCEEDED;
  }

AurumIndicatorStatus ReadSetup(const AurumIndicatorSnapshot &snapshot,const AurumRegimeResult &regime,
                               AurumSetupHistory &history,MqlTick &quote,AurumSetupResult &result)
  {
   ZeroMemory(result);
   result.reason=SETUP_REGIME_BLOCKED;
   if(regime.direction==REGIME_DIRECTION_BLOCKED)
      return INDICATORS_READY;
   const int count=SetupSettings.key_lookback+SetupSettings.max_retest_bars+2;
   const AurumIndicatorStatus status=Indicators.ReadSetupHistory(snapshot,count,history);
   if(status!=INDICATORS_READY)
      return status;

   long chart_mode;
   if(!SymbolInfoInteger(_Symbol,SYMBOL_CHART_MODE,chart_mode) || chart_mode!=SYMBOL_CHART_MODE_BID ||
      !SymbolInfoTick(_Symbol,quote))
     {
      result.reason=SETUP_QUOTE_INVALID;
      return INDICATORS_READY;
     }

   AurumEvaluateSetup(snapshot,regime,history,SetupSettings,quote,result);
   return INDICATORS_READY;
  }

string SignalReasons(const AurumSignalResult &result)
  {
   string text="WAIT | "+result.reasons[0]+" | SIGNAL ONLY";
   if(result.reason_count>1)
     {
      text+=" | Additional: ";
      for(int index=1;index<result.reason_count;++index)
         text+=(index==1 ? "" : ", ")+result.reasons[index];
     }
   return text;
  }

string SignalCandidate(const AurumSignalResult &result,const string separator)
  {
   if(result.technical_score<0)
      return "";
   string text=StringFormat("Technical candidate: %s | %s | %s | %s | Heuristic score: %d/100",
                            EnumToString(result.candidate.action),EnumToString(result.candidate.kind),
                            EnumToString(result.candidate.reason),result.signal_id,result.technical_score);
   for(int index=0;index<AURUM_SCORE_PARTS;++index)
      text+=separator+StringFormat("%s %s weight=%d (%s / %s)",result.parts[index].rule,
                                   result.parts[index].passed ? "PASS" : "FAIL",result.parts[index].weight,
                                   DoubleToString(result.parts[index].observed,8),
                                   DoubleToString(result.parts[index].reference,8));
   return text;
  }

AurumPlanStatus ReadTradePlan(const AurumIndicatorSnapshot &snapshot,const AurumSignalResult &signal,
                             const AurumSetupHistory &history,const MqlTick &quote,AurumTradePlan &plan)
  {
   if(signal.technical_score<0)
      return PLAN_NOT_EVALUATED;
   AurumPlanBroker broker;
   if(!SymbolInfoDouble(_Symbol,SYMBOL_POINT,broker.point) ||
      !SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE,broker.tick_size) ||
      !SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL,broker.stops_points) ||
      !SymbolInfoInteger(_Symbol,SYMBOL_TRADE_FREEZE_LEVEL,broker.freeze_points))
      return PLAN_BROKER_DATA_INVALID;
   return AurumEvaluateTradePlan(snapshot,signal.candidate,history,SetupSettings,PlanSettings,broker,quote,
                                 TimeTradeServer(),plan);
  }

string TradePlanText(const AurumSignalResult &signal,const AurumPlanStatus status,const AurumTradePlan &plan)
  {
   if(signal.technical_score<0 || status==PLAN_NOT_EVALUATED)
      return "";
   if(status!=PLAN_VALID)
      return "Plan: "+EnumToString(status);
   const string obstacle=plan.obstacle_close_price>0 ? DoubleToString(plan.obstacle_close_price,_Digits) : "none";
   return StringFormat("Plan indicative MARKET | Entry %s zone %s..%s | SL %s | TP %s | Net R:R %s | "+
                       "Pivot %s | Spread %s | Est. extra cost %s | Expires %s (server)",
                       DoubleToString(plan.entry,_Digits),DoubleToString(plan.zone_low,_Digits),
                       DoubleToString(plan.zone_high,_Digits),DoubleToString(plan.stop_loss,_Digits),
                       DoubleToString(plan.take_profit,_Digits),DoubleToString(plan.net_rr,4),obstacle,
                       DoubleToString(plan.spread,_Digits),DoubleToString(plan.round_trip_cost_price,8),
                       TimeToString(plan.expires_at,TIME_DATE|TIME_SECONDS));
  }

AurumSizingStatus ReadPositionSize(const AurumSignalResult &signal,const AurumTradePlan &plan,AurumPositionSize &size)
  {
   AurumVolumeRules volume;
   if(!SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN,volume.minimum) ||
      !SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP,volume.step) ||
      !SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX,volume.maximum))
      return SIZING_VOLUME_INVALID;
   AurumSizingAccount account;
   account.equity=AccountInfoDouble(ACCOUNT_EQUITY);
   account.free_margin=AccountInfoDouble(ACCOUNT_MARGIN_FREE);
   account.leverage=AccountInfoInteger(ACCOUNT_LEVERAGE);
   return AurumEvaluatePositionSize(_Symbol,signal.candidate.action,plan,TimeTradeServer(),SizingSettings,
                                    account,volume,size);
  }

string PositionSizeText(const AurumSizingStatus status,const AurumPositionSize &size)
  {
   if(status==SIZING_NOT_EVALUATED)
      return "";
   if(status!=SIZING_VALID)
      return "Sizing: "+EnumToString(status);
   return StringFormat("Sizing indicative | Lot %s | Loss %s / %s | Margin %s / %s | %s | Adverse entry %s",
                       DoubleToString(size.volume,8),DoubleToString(size.estimated_loss,2),
                       DoubleToString(size.risk_budget,2),DoubleToString(size.estimated_margin,2),
                       DoubleToString(size.margin_budget,2),AccountInfoString(ACCOUNT_CURRENCY),
                       DoubleToString(size.adverse_entry,_Digits));
  }

void RecordSignalDiagnostic(const string scope,AurumSignalResult &result,const string plan_text)
  {
   if(AurumClaimSignalDiagnostic(scope,(bool)MQLInfoInteger(MQL_TESTER),SetupClaimPath,LastSetupClaim,result))
      Print("SETUP_CONFIRMED | ",_Symbol," | ",TimeToString(result.candidate.bar_time,TIME_DATE|TIME_MINUTES),
            " (server) | ",SignalReasons(result)," | ",SignalCandidate(result," | ")," | ",plan_text);
  }

void OnTick()
  {
   string header=StringFormat("Aurum v3 foundation\nSymbol: %s | Leverage aktual: 1:%I64d\n",
                             _Symbol,AccountInfoInteger(ACCOUNT_LEVERAGE));
   const string scope=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol);
   AurumAccountRiskResult account_risk;
   AccountRisk.Read(_Symbol,RiskSettings,InpEmergencyKillSwitch,account_risk);
   if(InpEmergencyKillSwitch || (!MQLInfoInteger(MQL_TESTER) && !TerminalInfoInteger(TERMINAL_CONNECTED)))
     {
      Comment(header,InpEmergencyKillSwitch ? "WAIT | KILL_SWITCH" : AurumFoundationStatus());
      return;
     }

   AurumIndicatorSnapshot snapshot;
   const AurumIndicatorStatus status=Indicators.ReadLatest(snapshot);
   AurumRegimeResult regime;
   AurumClassifyRegime(status,snapshot,RegimeSettings,regime);
   const string regime_line=StringFormat("\nRegime: %s | %s | %s",EnumToString(regime.regime),
                                         EnumToString(regime.direction),EnumToString(regime.reason));
   AurumSetupResult setup;
   AurumSetupHistory history;
   MqlTick quote;
   ZeroMemory(setup);
   AurumIndicatorStatus setup_status=status;
   if(status==INDICATORS_READY)
      setup_status=ReadSetup(snapshot,regime,history,quote,setup);

   AurumSignalResult signal;
   const string latest_scope=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol);
   if(scope!=latest_scope)
     {
      Comment(header,"WAIT | SIGNAL_ACCOUNT_CHANGED | SIGNAL ONLY");
      return;
     }
   AurumEvaluateSignal(status,snapshot,RegimeSettings,regime,setup_status,setup,scope,
                       InpRequireNewsFilter,InpRequireAI,signal);
   if(status!=INDICATORS_READY)
     {
      AurumAddAccountRiskBlocks(account_risk,signal);
      Comment(header,SignalReasons(signal),regime_line);
      return;
     }
   AurumTradePlan plan;
   ZeroMemory(plan);
   const AurumPlanStatus plan_status=ReadTradePlan(snapshot,signal,history,quote,plan);
   AurumPositionSize size;
   ZeroMemory(size);
   const AurumSizingStatus sizing_status=plan_status==PLAN_VALID
                                       ? ReadPositionSize(signal,plan,size) : SIZING_NOT_EVALUATED;
   if(AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol)!=scope ||
      iTime(_Symbol,PERIOD_M15,0)!=snapshot.decision_time ||
      (plan_status==PLAN_VALID && TimeTradeServer()>=plan.expires_at))
     {
      Comment(header,"WAIT | PLAN_CONTEXT_CHANGED | SIGNAL ONLY");
      return;
     }
   if(plan_status!=PLAN_VALID && plan_status!=PLAN_NOT_EVALUATED)
      AurumAddSignalBlock(signal,EnumToString(plan_status));
   if(sizing_status!=SIZING_VALID && sizing_status!=SIZING_NOT_EVALUATED)
      AurumAddSignalBlock(signal,EnumToString(sizing_status));
   AurumAddAccountRiskBlocks(account_risk,signal);

   const string candidate=SignalCandidate(signal,"\n");
   const string plan_text=TradePlanText(signal,plan_status,plan);
   const string size_text=PositionSizeText(sizing_status,size);
   RecordSignalDiagnostic(scope,signal,plan_text+(size_text=="" ? "" : " | "+size_text));
   Comment(header,SignalReasons(signal),regime_line,candidate=="" ? "" : "\n"+candidate,
           plan_text=="" ? "" : "\n"+plan_text,
           size_text=="" ? "" : "\n"+size_text,
           "\nBar open (waktu server) M15 ",TimeToString(snapshot.m15_open,TIME_DATE|TIME_MINUTES),
           " | H1 ",TimeToString(snapshot.h1_open,TIME_DATE|TIME_MINUTES),
           " | H4 ",TimeToString(snapshot.h4_open,TIME_DATE|TIME_MINUTES),
           "\nEMA M15 fast / slow: ",DoubleToString(snapshot.ema_m15_fast,8)," / ",DoubleToString(snapshot.ema_m15_slow,8),
           "\nEMA H1 fast / slow: ",DoubleToString(snapshot.ema_h1_fast,8)," / ",DoubleToString(snapshot.ema_h1_slow,8),
           "\nEMA H4 fast / slow: ",DoubleToString(snapshot.ema_h4_fast,8)," / ",DoubleToString(snapshot.ema_h4_slow,8),
           "\nRSI: ",DoubleToString(snapshot.rsi,8),
           " | MACD main / signal: ",DoubleToString(snapshot.macd_main,8)," / ",DoubleToString(snapshot.macd_signal,8),
           "\nADX / +DI / -DI: ",DoubleToString(snapshot.adx,8)," / ",DoubleToString(snapshot.plus_di,8),
           " / ",DoubleToString(snapshot.minus_di,8)," | ATR: ",DoubleToString(snapshot.atr,8),
           "\nATR baseline: ",DoubleToString(snapshot.prior_atr_mean,8),
           " | Spread: ",DoubleToString(snapshot.spread_price,8),
           " | Range: ",DoubleToString(snapshot.range_price,8));
  }

void OnTrade()
  {
   AccountRisk.InvalidateHistory();
  }

void OnDeinit(const int reason)
  {
   Indicators.Release();
   Comment("");
  }
