#property strict
#property version "3.00"
#property description "Sinyal closed-bar dan eksekusi demo dengan proteksi akun."

#include <Aurum/Status.mqh>
#include <Aurum/SignalDecision.mqh>
#include <Aurum/SignalBridge.mqh>
#include <Aurum/TesterReplay.mqh>
#include <Aurum/PositionSizing.mqh>
#include <Aurum/AccountRiskState.mqh>
#include <Aurum/PositionManagement.mqh>
#include <Aurum/MarketSafetyTerminal.mqh>
#include <Aurum/DashboardSnapshot.mqh>
#include <Aurum/AuditJournal.mqh>

input bool InpSignalOnly = true;
input bool InpEnableAutoTrade = false;
input bool InpDemoOnly = true;
input bool InpDashboardSnapshot = false; // Publish a local read-only monitoring snapshot.
input string InpLiveTradingConfirmation = ""; // Reserved. This build rejects all nonempty values.
input bool InpRequireLeverage2000 = true;
input bool InpRequireAI = false;
input string InpAIModelVersion = "";     // Registry model version (lowercase SHA-256)
input long InpAIModelExpiryUtc = 0;      // Registry expiry, UTC epoch seconds
input int InpAuditAlertCooldownSeconds = 300;
input int InpAISignalTtlSeconds = 120;
input string InpTesterReplaySha256 = "";
input int InpTesterReplayServerOffsetMinutes = 0;
input bool InpRequireNewsFilter = true;
input int InpActiveSessionStartMinute = 0;
input int InpActiveSessionEndMinute = 1440;
input int InpRolloverMinute = 0;
input int InpRolloverMinutesBefore = 15;
input int InpRolloverMinutesAfter = 15;
input int InpNewsMinutesBefore = 30;
input int InpNewsMinutesAfter = 15;
input bool InpTesterNewsFixture = false;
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
input int InpExecutionDeviationPoints = 0;
input bool InpProvisionDemoExecutionState = false;
input double InpBreakEvenAtR = 1.0;
input double InpTrailingStartR = 1.5;
input double InpTrailingAtrMultiplier = 2.0;
input bool InpPartialTp = false;
input double InpPartialTpAtR = 1.5;
input double InpPartialTpFraction = 0.5;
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
AurumPositionSettings PositionSettings;
AurumAccountRisk AccountRisk;
AurumMarketSettings MarketSettings;
AurumTerminalCalendar TerminalCalendar;
AurumTesterReplay TesterReplay;
AurumDashboardSnapshot DashboardSnapshot;
bool DashboardDisconnected;
string DashboardScope;
datetime LastReplayDecision;
bool ProvisionReady;
string SetupClaimPath;
datetime LastSetupClaim;
datetime LastExecutionCheck;
string ExecutionStatus;
string LastSubmittedSignal;
string PositionStatus;
string PanelScope;
datetime PanelBar;
datetime PanelExpiry;
long PanelAiExpiryUtc;
long PanelAuditBarUtc;
string PanelAuditSignal;
string LastAuditDecision;
string LastAuditRejection;

struct AurumAIReading
  {
   string status;
   AurumBridgeSignal prediction;
   long utc_offset;
  };

int OnInit()
  {
   if(InpAuditAlertCooldownSeconds<=0 || InpAuditAlertCooldownSeconds>86400)
     {
      Print("AUDIT_SETTINGS_INVALID");
      return INIT_PARAMETERS_INCORRECT;
     }
   const string execution_block=AurumExecutionSettingsBlock(InpSignalOnly,InpEnableAutoTrade,InpDemoOnly,
                                                           InpLiveTradingConfirmation,InpExecutionDeviationPoints,
                                                           InpProvisionDemoExecutionState);
   if(execution_block!="")
     {
      Print(execution_block);
      return INIT_PARAMETERS_INCORRECT;
     }
   if(InpTesterReplaySha256!="")
     {
      if(!MQLInfoInteger(MQL_TESTER) || MQLInfoInteger(MQL_OPTIMIZATION) ||
         !InpSignalOnly || !InpRequireAI || InpProvisionDemoExecutionState ||
         InpTesterReplayServerOffsetMinutes < -720 || InpTesterReplayServerOffsetMinutes > 840 ||
         InpTesterReplayServerOffsetMinutes%15!=0)
        {
         Print("REPLAY_SETTINGS_INVALID");
         return INIT_PARAMETERS_INCORRECT;
        }
      const string status=TesterReplay.Load(InpTesterReplaySha256,_Symbol,InpAISignalTtlSeconds);
      if(status!="REPLAY_LOADED")
        {
         Print(status);
         return INIT_FAILED;
        }
      LastReplayDecision=0;
      Print("REPLAY_LOADED | ",InpTesterReplaySha256," | ",TesterReplay.Version());
     }
   MarketSettings.session_start=InpActiveSessionStartMinute;
   MarketSettings.session_end=InpActiveSessionEndMinute;
   MarketSettings.rollover_minute=InpRolloverMinute;
   MarketSettings.rollover_before=InpRolloverMinutesBefore;
   MarketSettings.rollover_after=InpRolloverMinutesAfter;
   MarketSettings.news_before=InpNewsMinutesBefore;
   MarketSettings.news_after=InpNewsMinutesAfter;
   if(!AurumValidMarketSettings(MarketSettings) || (InpTesterNewsFixture && !MQLInfoInteger(MQL_TESTER)))
     {
      Print("MARKET_SAFETY_SETTINGS_INVALID");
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
   PositionSettings.break_even_r=InpBreakEvenAtR;
   PositionSettings.trailing_r=InpTrailingStartR;
   PositionSettings.trailing_atr=InpTrailingAtrMultiplier;
   PositionSettings.partial_enabled=InpPartialTp;
   PositionSettings.partial_r=InpPartialTpAtR;
   PositionSettings.partial_fraction=InpPartialTpFraction;
   PositionSettings.cost_price=InpPlanRoundTripCostPrice;
   PositionSettings.quote_age=InpPlanMaxQuoteAgeSeconds;
   if(!AurumValidPositionSettings(PositionSettings))
     {
      Print("POSITION_SETTINGS_INVALID");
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
   LastExecutionCheck=0;
   ExecutionStatus="";
   ProvisionReady=false;
   TerminalCalendar.Invalidate();
   if(!EventSetTimer(1))
     {
      Print("EXECUTION_TIMER_UNAVAILABLE");
      return INIT_FAILED;
     }
   Comment(ChartHeader(),InpEmergencyKillSwitch ? "WAIT | KILL_SWITCH" : AurumFoundationStatus(InpSignalOnly));
   if(InpDashboardSnapshot && !MQLInfoInteger(MQL_TESTER))
     {
      DashboardSnapshot.Open();
      PublishDashboardWait(InpEmergencyKillSwitch ? "KILL_SWITCH" : "WAITING_FOR_TICK");
     }
   return INIT_SUCCEEDED;
  }

AurumIndicatorStatus ReadSetup(const AurumIndicatorSnapshot &snapshot,const AurumRegimeResult &regime,
                               AurumSetupHistory &history,const MqlTick &quote,AurumSetupResult &result)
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
      quote.time_msc<=0)
     {
      result.reason=SETUP_QUOTE_INVALID;
      return INDICATORS_READY;
     }

   AurumEvaluateSetup(snapshot,regime,history,SetupSettings,quote,result);
   return INDICATORS_READY;
  }

datetime ReadEntryMarketSafety(const string scope,const bool snapshot_ready,const AurumIndicatorSnapshot &snapshot,
                               const MqlTick &quote,AurumMarketSafety &market)
  {
   const bool tester=(bool)MQLInfoInteger(MQL_TESTER);
   const datetime now=tester ? TimeCurrent() : TimeTradeServer();
   market.spread_reason="";
   if(snapshot_ready)
     {
      const datetime quote_time=quote.time_msc>0 && quote.time_msc/1000==quote.time ? quote.time : 0;
      market.spread_reason=AurumEntrySpreadReason(quote.bid,quote.ask,snapshot.prior_atr_mean,
                                                 RegimeSettings.max_spread_atr_ratio,quote_time,now,
                                                 PlanSettings.max_quote_age_seconds);
     }
   MqlDateTime time;
   market.session_reason="SESSION_UNKNOWN";
   if(now>0 && TimeToStruct(now,time))
     {
      const int second=time.hour*3600+time.min*60+time.sec;
      market.session_reason=AurumEntrySessionReason(MarketSettings,second);
      if(market.session_reason=="")
         market.session_reason=AurumBrokerSessionReason(_Symbol,time.day_of_week,second);
     }
   market.news=InpRequireNewsFilter ?
               (tester ? AurumReplayTesterNews(InpTesterNewsFixture,now,MarketSettings) :
                         TerminalCalendar.Read(scope,now,MarketSettings)) : AURUM_NEWS_UNKNOWN;
   return now;
  }

void ReadEntryAI(const string scope,const bool snapshot_ready,const AurumIndicatorSnapshot &snapshot,
                 const MqlTick &quote,AurumAIReading &reading)
  {
   AurumBridgeReset(reading.prediction);
   reading.utc_offset=0;
   reading.status="ML_NOT_CONFIGURED";
   if(MQLInfoInteger(MQL_TESTER) && InpTesterReplaySha256!="")
     {
      reading.utc_offset=InpTesterReplayServerOffsetMinutes*60;
      reading.status=TesterReplay.Read(iTime(_Symbol,PERIOD_M15,1),iTime(_Symbol,PERIOD_M15,0),
                                      TimeCurrent(),(int)reading.utc_offset,reading.prediction);
      return;
     }
   if(InpAIModelVersion=="")
      return;
   reading.status="ML_TESTER_UNAVAILABLE";
   if(MQLInfoInteger(MQL_TESTER))
      return;
   reading.status="ML_POLICY_INVALID";
   if(!AurumBridgeModelVersion(InpAIModelVersion) || InpAIModelExpiryUtc<=0 ||
      InpAISignalTtlSeconds<=0 || InpAISignalTtlSeconds>AURUM_BRIDGE_BAR_SECONDS)
      return;

   AurumBridgeContext context;
   const long login=AccountInfoInteger(ACCOUNT_LOGIN);
   context.account_login=IntegerToString(login);
   context.server=AccountInfoString(ACCOUNT_SERVER);
   context.symbol=_Symbol;
   context.now_utc=(long)TimeGMT();
   context.model_version=InpAIModelVersion;
   context.model_expiry_utc=InpAIModelExpiryUtc;
   context.ttl_seconds=InpAISignalTtlSeconds;
   reading.status="ML_CONTEXT_INVALID";
   if(!snapshot_ready || !TerminalInfoInteger(TERMINAL_CONNECTED) || scope=="" ||
      AurumSignalScope(login,context.server,_Symbol)!=scope ||
      !AurumSignalUtc((long)TimeTradeServer(),context.now_utc,(long)quote.time,(long)snapshot.m15_open,
                      (long)snapshot.decision_time,InpPlanMaxQuoteAgeSeconds,
                      context.bar_open_utc,reading.utc_offset))
      return;
   if(context.now_utc>=context.model_expiry_utc)
     {
      reading.status="ML_MODEL_EXPIRED";
      return;
     }
   reading.status=AurumBridgeRead(context,reading.prediction);
   if(reading.status!="BRIDGE_VALID")
      return;

   const long now_utc=(long)TimeGMT();
   long bar_utc,offset;
   if(!TerminalInfoInteger(TERMINAL_CONNECTED) ||
      AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol)!=scope ||
      iTime(_Symbol,PERIOD_M15,1)!=snapshot.m15_open || iTime(_Symbol,PERIOD_M15,0)!=snapshot.decision_time ||
      now_utc<context.now_utc ||
      !AurumSignalUtc((long)TimeTradeServer(),now_utc,(long)quote.time,(long)snapshot.m15_open,
                      (long)snapshot.decision_time,InpPlanMaxQuoteAgeSeconds,bar_utc,offset) ||
      bar_utc!=context.bar_open_utc || offset!=reading.utc_offset)
      reading.status="ML_CONTEXT_INVALID";
   else if(now_utc>=reading.prediction.expiry_utc)
      reading.status="BRIDGE_STALE";
   if(reading.status!="BRIDGE_VALID")
      AurumBridgeReset(reading.prediction);
  }

void ApplyEntryAI(const AurumAIReading &ai,AurumSignalResult &signal)
  {
   const string block=AurumAIBlock(InpRequireAI,ai.status,ai.prediction.action,signal);
   if(block!="")
      AurumAddSignalReason(signal,block);
  }

string SignalAIText(const AurumAIReading &reading)
  {
   if(reading.status!="BRIDGE_VALID")
      return (InpRequireAI ? "AI REQUIRED | " : "RULES_ONLY | ")+reading.status;
   return StringFormat("%s | %s | p_buy %.6f | p_sell %.6f | p_wait %.6f\nModel %s | expires %s UTC",
                       InpTesterReplaySha256=="" ? "RULES+ML" : "OOS REPLAY",
                       reading.prediction.action,reading.prediction.p_buy,reading.prediction.p_sell,
                       reading.prediction.p_wait,InpTesterReplaySha256=="" ? InpAIModelVersion : TesterReplay.Version(),
                       TimeToString((datetime)reading.prediction.expiry_utc,TIME_DATE|TIME_SECONDS));
  }

void RecordTesterReplay(const AurumAIReading &ai,const string action,const AurumSignalResult &signal,
                        const string context_reason="")
  {
   if(InpTesterReplaySha256=="")
      return;
   const datetime decision=iTime(_Symbol,PERIOD_M15,0);
   if(decision<=0 || decision==LastReplayDecision)
      return;
   LastReplayDecision=decision;
   const bool valid=ai.status=="BRIDGE_VALID";
   const string probabilities=valid ? StringFormat("%.17g|%.17g|%.17g",ai.prediction.p_buy,
                                                   ai.prediction.p_sell,ai.prediction.p_wait) : "-|-|-";
   string reasons=context_reason;
   if(reasons=="")
      for(int index=0;index<signal.reason_count;++index)
         reasons+=(index==0 ? "" : ",")+signal.reasons[index];
   PrintFormat("OOS_REPLAY|%I64d|%s|%s|%s|%s|%s|%s",(long)decision-ai.utc_offset,
               TesterReplay.Version(),ai.status,valid ? ai.prediction.action : "WAIT",
               probabilities,action,reasons=="" ? "-" : reasons);
  }

string SignalReasons(const string action,const AurumSignalResult &result)
  {
   string text=action;
   if(result.reason_count>0)
      text+=" | "+result.reasons[0];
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
                             const AurumSetupHistory &history,const MqlTick &quote,AurumTradePlan &plan,
                             const int deviation_points=0)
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
                                 TimeTradeServer(),plan,deviation_points);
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

void RecordSignalDiagnostic(const string scope,const AurumSignalResult &result,const string action,
                            const string plan_text)
  {
   AurumSignalResult diagnostic=result;
   if(AurumClaimSignalDiagnostic(scope,(bool)MQLInfoInteger(MQL_TESTER),SetupClaimPath,LastSetupClaim,diagnostic))
      Print("SETUP_CONFIRMED | ",_Symbol," | ",TimeToString(result.candidate.bar_time,TIME_DATE|TIME_MINUTES),
            " (server) | ",SignalReasons(action,result)," | ",SignalCandidate(result," | ")," | ",plan_text);
  }

void RecordAuditDecision(const string scope,const datetime bar,const long bar_utc,const string action,
                         const string reason,const AurumSignalResult &signal,const string ai_status)
  {
   AurumAuditEvent event;
   AurumAuditInit(event,"decision",action=="WAIT" ? "WARN" : "INFO",reason,action);
   event.signal=signal.signal_id;
   event.bar_utc=bar_utc;
   event.model=AurumBridgeModelVersion(InpAIModelVersion) ? InpAIModelVersion : "";
   event.model_status=ai_status;
   for(int index=0;index<signal.reason_count;++index)
      event.reasons+=(index==0 ? "" : "|")+signal.reasons[index];
   const string identity=IntegerToString(bar>0 ? (long)bar : (long)TimeGMT()/900*900);
   const string account=scope=="" ? "unknown" : scope;
   const string key=account+"|"+identity+"|"+action+"|"+reason+"|"+signal.signal_id+"|"+
                    ai_status+"|"+event.reasons+"|"+IntegerToString(bar_utc);
   if(key==LastAuditDecision)
      return;
   if(bar_utc>0 && event.model!="")
     {
      AurumBridgeContext context;
      context.account_login=IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN));
      context.server=AccountInfoString(ACCOUNT_SERVER);
      context.symbol=_Symbol;
      event.prediction_ref=AurumAuditPredictionReference(AurumBridgeFilename(context),bar_utc,event.model);
     }
   if(AurumAuditWriteChecked(event,account,identity))
      LastAuditDecision=key;
  }

void RecordEntryAudit(const string account,const AurumExecutionRecord &record,const string reason,
                      const string result,const string symbol="",const uint check_retcode=0)
  {
   AurumAuditEvent event;
   AurumAuditInit(event,"entry",result=="REJECTED" ? "WARN" : "INFO",reason,result);
   event.signal=AurumExecutionSignalId(record.signal);
   event.symbol=symbol;
   event.order=record.order;
   event.deal=record.deal;
   event.retcode=check_retcode!=0 ? check_retcode : record.retcode;
   if(result=="FILLED")
     {
      const long position=HistoryDealGetInteger(record.deal,DEAL_POSITION_ID);
      if(position>0)
         event.position=(ulong)position;
     }
   AurumAuditWriteChecked(event,account,event.signal+"|"+IntegerToString(record.attempt));
  }

bool ExecutionContextMatches(const string account,const string scope,const AurumIndicatorSnapshot &snapshot,
                             const MqlTick &quote,const AurumTradePlan &plan)
  {
   MqlTick latest;
   const datetime now=TimeTradeServer();
   return AurumDemoTradingAllowed() && !InpEmergencyKillSwitch &&
          AurumExecutionAccount()==account &&
          AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol)==scope &&
          iTime(_Symbol,PERIOD_M15,0)==snapshot.decision_time &&
          now>=quote.time && now<plan.expires_at &&
          SymbolInfoTick(_Symbol,latest) && latest.time_msc==quote.time_msc &&
          latest.bid==quote.bid && latest.ask==quote.ask;
  }

string TryDemoEntry(const int journal,const string account,const string scope,const AurumExecutionRecord &previous,
                    const bool seen,AurumExecutionRecord &candidate)
  {
   if(candidate.signal==0)
      return "";
   if(InpEmergencyKillSwitch)
      return "KILL_SWITCH";
   if(!AurumDemoTradingAllowed())
      return "EXECUTION_TRADE_DISABLED";

   AurumIndicatorSnapshot snapshot;
   const AurumIndicatorStatus indicator_status=Indicators.ReadLatest(snapshot);
   if(indicator_status!=INDICATORS_READY)
      return EnumToString(indicator_status);
   AurumRegimeResult regime;
   AurumClassifyRegime(indicator_status,snapshot,RegimeSettings,regime);
   AurumSetupHistory history;
   AurumSetupResult setup;
   MqlTick quote;
   if(!SymbolInfoTick(_Symbol,quote))
      ZeroMemory(quote);
   const AurumIndicatorStatus setup_status=ReadSetup(snapshot,regime,history,quote,setup);
   AurumMarketSafety market;
   ReadEntryMarketSafety(scope,true,snapshot,quote,market);
   AurumSignalResult signal;
   AurumEvaluateSignal(indicator_status,snapshot,RegimeSettings,regime,setup_status,setup,scope,
                        InpRequireNewsFilter,signal,
                        market.news,market.session_reason,market.spread_reason);
   AurumAIReading ai;
   ReadEntryAI(scope,true,snapshot,quote,ai);
   ApplyEntryAI(ai,signal);
   if(signal.reason_count!=0)
      return signal.reasons[0];
   if(signal.signal_id!=AurumExecutionSignalId(candidate.signal))
      return "EXECUTION_SIGNAL_CHANGED";
   candidate.quote_msc=quote.time_msc;
   candidate.attempt=AurumExecutionAttempt(previous,candidate,seen);
   if(candidate.attempt==0)
      return "EXECUTION_RETRY_WAIT_QUOTE";
   // Refresh AU-013 under the account-wide reservation lock before checking the exact request.
   AurumAccountRiskResult risk;
   AccountRisk.InvalidateHistory();
   AccountRisk.Read(_Symbol,RiskSettings,InpEmergencyKillSwitch,risk);
   AurumAddAccountRiskBlocks(risk,signal);
   if(signal.reason_count!=0)
      return signal.reasons[0];
   AurumTradePlan plan;
   const AurumPlanStatus plan_status=ReadTradePlan(snapshot,signal,history,quote,plan,InpExecutionDeviationPoints);
   if(plan_status!=PLAN_VALID)
      return EnumToString(plan_status);
   AurumPositionSize size;
   const AurumSizingStatus sizing_status=ReadPositionSize(signal,plan,size);
   if(sizing_status!=SIZING_VALID)
      return EnumToString(sizing_status);

   MqlTradeRequest request;
   if(!AurumDemoRequest(_Symbol,candidate.side,candidate.magic,InpExecutionDeviationPoints,quote,plan,size,
                        signal.signal_id,request))
      return "EXECUTION_REQUEST_INVALID";
   MqlTradeCheckResult checked;
   ZeroMemory(checked);
   if(!ExecutionContextMatches(account,scope,snapshot,quote,plan))
      return "EXECUTION_CONTEXT_CHANGED";
   ResetLastError();
   if(!OrderCheck(request,checked) || (checked.retcode!=0 && checked.retcode!=TRADE_RETCODE_DONE) ||
      !AurumRiskNumber(checked.margin_free) || checked.margin_free<0)
     {
      PrintFormat("DEMO_EXECUTION_CHECK | signal=%s | retcode=%u | error=%d",
                  signal.signal_id,checked.retcode,GetLastError());
      RecordEntryAudit(account,candidate,"EXECUTION_CHECK_REJECTED","REJECTED","",checked.retcode);
      return "EXECUTION_CHECK_REJECTED";
     }
   if(!ExecutionContextMatches(account,scope,snapshot,quote,plan))
      return "EXECUTION_CONTEXT_CHANGED";
   candidate.phase=EXEC_RESERVED;
   if(!AurumAppendExecution(journal,candidate))
      return "EXECUTION_STATE_UNAVAILABLE";
   RecordEntryAudit(account,candidate,"EXECUTION_RESERVED","PENDING");
   // A crash here leaves a durable reservation. Unknown outcomes always block further sends.
   string final_block=InpEmergencyKillSwitch ? "KILL_SWITCH" : AurumExecutionExposure(_Symbol,candidate.magic,false);
   datetime market_time=0;
   if(final_block=="")
     {
      market_time=ReadEntryMarketSafety(scope,true,snapshot,quote,market);
      final_block=AurumMarketEntryBlock(market,InpRequireNewsFilter);
      if(final_block=="" && (!ExecutionContextMatches(account,scope,snapshot,quote,plan) ||
                            TimeTradeServer()!=market_time))
         final_block="EXECUTION_CONTEXT_CHANGED";
     }
   if(final_block=="")
     {
      AurumAIReading latest_ai;
      ReadEntryAI(scope,true,snapshot,quote,latest_ai);
      final_block=AurumRecheckAI(InpRequireAI,ai.status,latest_ai.status,latest_ai.prediction.action,signal);
      if(final_block=="")
        {
         // Equity and account limits can change without a new quote on this chart.
         AccountRisk.InvalidateHistory();
         AccountRisk.Read(_Symbol,RiskSettings,InpEmergencyKillSwitch,risk);
         AurumAddAccountRiskBlocks(risk,signal);
         if(signal.reason_count!=0)
            final_block=signal.reasons[0];
        }
      if(final_block=="" && !AurumExecutionBudgetStillValid(request,plan,size,SizingSettings))
         final_block="EXECUTION_BUDGET_CHANGED";
      if(final_block=="" && (!ExecutionContextMatches(account,scope,snapshot,quote,plan) ||
                            TimeTradeServer()!=market_time))
         final_block="EXECUTION_CONTEXT_CHANGED";
      if(final_block=="" && latest_ai.status=="BRIDGE_VALID" &&
         (latest_ai.utc_offset!=ai.utc_offset || TimeGMT()>=latest_ai.prediction.expiry_utc))
         final_block=latest_ai.utc_offset!=ai.utc_offset ? "ML_CONTEXT_CHANGED" : "BRIDGE_STALE";
     }
   if(final_block!="")
     {
      candidate.phase=EXEC_SETTLED;
      if(!AurumAppendExecution(journal,candidate))
         return "EXECUTION_STATE_UNAVAILABLE";
      return final_block;
     }

   LastSubmittedSignal=signal.signal_id;
   MqlTradeResult result;
   ZeroMemory(result);
   if(!AurumSubmitDemoRequest(account,request,result))
     {
      candidate.phase=EXEC_SETTLED;
      return AurumAppendExecution(journal,candidate) ? "EXECUTION_TRADE_DISABLED" : "EXECUTION_STATE_UNAVAILABLE";
     }
   AccountRisk.InvalidateHistory();
   candidate.order=result.order;
   candidate.deal=result.deal;
   candidate.retcode=result.retcode;
   candidate.phase=result.retcode_external==0 ?
                   AurumExecutionResponse(result.retcode,result.order,result.deal,candidate.attempt) : EXEC_AWAITING;
   if(!AurumAppendExecution(journal,candidate))
      return "EXECUTION_STATE_UNAVAILABLE";
   RecordEntryAudit(account,candidate,"EXECUTION_BROKER_RESPONSE",
                    candidate.phase==EXEC_SETTLED || candidate.phase==EXEC_RETRY ? "REJECTED" : "PENDING");
   if(candidate.phase==EXEC_RETRY)
      return "EXECUTION_RETRY_WAIT_QUOTE";
   return candidate.phase==EXEC_SETTLED ? "EXECUTION_REJECTED" : "EXECUTION_RECONCILE_PENDING";
  }

bool ManageChartPositions(const int lock,const int journal,const long header,const string account,
                          const bool allow_send)
  {
   string status="";
   bool safe=true;
   AurumPositionTrail trail;
   ZeroMemory(trail);
   if(allow_send)
      Indicators.ReadPositionTrail(trail.atr,trail.close,trail.low,trail.high,trail.bar_close);
   const int count=PositionsTotal();
   for(int index=0;index<count;++index)
     {
      ResetLastError();
      const ulong ticket=PositionGetTicket(index);
      const string symbol=PositionGetString(POSITION_SYMBOL);
      const long magic=PositionGetInteger(POSITION_MAGIC);
      if(ticket==0 || GetLastError()!=0 || symbol=="")
        {
         safe=false;
         status="POSITION_OWNERSHIP_UNKNOWN";
         break;
        }
      if(magic!=InpRiskMagic)
         continue;
      if(symbol!=_Symbol)
        {
         // Another chart owns this symbol. A pending action there still blocks entry here.
         const long identifier=PositionGetInteger(POSITION_IDENTIFIER);
         AurumPositionActions other;
         if(GetLastError()!=0 || identifier<=0 ||
            !AurumReadPositionActions(lock,header,(ulong)identifier,0,other) ||
            other.stop.action==POSITION_STOP_PENDING || other.partial.action==POSITION_PARTIAL_PENDING)
           {
            status="POSITION_OTHER_SYMBOL_UNRECONCILED";
            safe=false;
           }
         continue;
        }
      bool entry_safe;
      const string current=AurumManagePosition(lock,journal,header,account,_Symbol,InpRiskMagic,
                                               InpExecutionDeviationPoints,PositionSettings,trail,
                                               ticket,allow_send,entry_safe);
      if(!entry_safe || (safe && current!=""))
         status=current;
      safe=safe && entry_safe;
     }
   if(PositionsTotal()!=count || AurumExecutionAccount()!=account)
     {
      status="POSITION_CONTEXT_CHANGED";
      safe=false;
     }
   // The timer observes state but leaves the last actionable tick status visible.
   if(status!="" || allow_send)
     {
      if(status!="" && status!=PositionStatus)
         Print("POSITION_MANAGEMENT | ",status," | symbol=",_Symbol);
      PositionStatus=status;
     }
   return safe;
  }

string ProcessDemoJournal(const int lock,const int journal,const long header,const string account,const string scope,
                          AurumExecutionRecord &candidate,const bool manage)
  {
   AurumExecutionRecord previous;
   AurumExecutionRecord symbol_fill;
   bool seen=false;
   if(!AurumReadExecutions(journal,header,candidate,previous,symbol_fill,seen))
      return "EXECUTION_STATE_UNAVAILABLE";
   if(previous.signal!=0 && previous.magic!=InpRiskMagic)
      return "EXECUTION_MAGIC_CHANGED";
   if(AurumExecutionAccount()!=account || !AurumDemoAccount())
      return "EXECUTION_CONTEXT_CHANGED";
   if(AurumExecutionPending(previous))
     {
      const string pending=AurumReconcileExecution(previous,TimeTradeServer());
      if(pending!="")
        {
         // Inspect active protection even before the order/deal becomes visible in history.
         const string exposure=AurumExecutionExposure(_Symbol,InpRiskMagic,false);
         return exposure=="EXECUTION_PROTECTION_MISSING" ? exposure : pending;
        }
      if(AurumExecutionAccount()!=account || !AurumDemoAccount())
         return "EXECUTION_CONTEXT_CHANGED";
      if(previous.deal!=0)
        {
         // Publish AU-013's daily entry floor before releasing the cross-chart reservation.
         AurumAccountRiskResult settled_risk;
         AccountRisk.InvalidateHistory();
         AccountRisk.Read(_Symbol,RiskSettings,false,settled_risk);
         if(settled_risk.history!=RISK_ACCOUNT_READY ||
            (settled_risk.daily!=RISK_ACCOUNT_READY && settled_risk.daily!=DAILY_LOSS_LIMIT) ||
            !AurumExecutionRiskSeesFill(previous.deal))
            return "EXECUTION_RISK_RECONCILE_PENDING";
        }
      if(AurumExecutionAccount()!=account || !AurumDemoAccount())
         return "EXECUTION_CONTEXT_CHANGED";
      if(!AurumAppendExecution(journal,previous))
         return "EXECUTION_STATE_UNAVAILABLE";
      PrintFormat("DEMO_EXECUTION_RECONCILED | signal=%s | magic=%I64d | order=%I64u | deal=%I64u | retcode=%u",
                  AurumExecutionSignalId(previous.signal),previous.magic,previous.order,previous.deal,previous.retcode);
      const string executed_symbol=HistoryOrderGetString(previous.order,ORDER_SYMBOL);
      RecordEntryAudit(account,previous,previous.deal==0 ? "EXECUTION_NO_FILL_CONFIRMED" : "EXECUTION_FILL_RECONCILED",
                       previous.deal==0 ? "NO_FILL" : "FILLED",executed_symbol);
      // A fresh attempt, if any, will refresh all broker state on the next tick.
      return previous.deal==0 ? "EXECUTION_NO_FILL_CONFIRMED" : "EXECUTION_FILL_RECONCILED";
     }
   if(!ManageChartPositions(lock,journal,header,account,manage))
      return PositionStatus;
   const string exposure=AurumExecutionExposure(_Symbol,InpRiskMagic,false);
   if(exposure!="")
      return exposure;
   if(candidate.signal==0)
      return "";
   if(seen && (previous.phase!=EXEC_RETRY || !AurumSameExecution(previous,candidate)))
      return "EXECUTION_DUPLICATE_SIGNAL";
   if(symbol_fill.deal!=0)
     {
      // A second terminal must observe the prior fill and position lifecycle for this symbol.
      const string unsettled=AurumReconcileExecution(symbol_fill,TimeTradeServer());
      if(unsettled!="")
         return unsettled;
     }
   if(previous.phase==EXEC_RETRY)
     {
      ulong prior_order=0;
      if(!AurumFindExecutionOrder(previous,TimeTradeServer(),prior_order) || prior_order!=0)
         return "EXECUTION_RETRY_BROKER_EVIDENCE";
     }
   return TryDemoEntry(journal,account,scope,previous,seen,candidate);
  }

string RunDemoExecution(const string scope,const AurumSignalResult &signal,const bool eligible,
                        const bool provision=false,const bool manage=false)
  {
   if(!AurumDemoAccount())
      return "EXECUTION_DEMO_REQUIRED";
   const string account=AurumExecutionAccount();
   if(account=="")
      return "EXECUTION_CONTEXT_CHANGED";
   const string path="Aurum_execution_v1_"+AurumSignalDigest(account);
   const string anchor=path+".lock";
   const string journal_path=path+".bin";
   if(!provision && !FileIsExist(anchor,FILE_COMMON))
      return FileIsExist(journal_path,FILE_COMMON) ? "EXECUTION_STATE_UNAVAILABLE" : "EXECUTION_STATE_MISSING";
   AurumExecutionRecord candidate;
   ZeroMemory(candidate);
   candidate.symbol=AurumSignalHash(_Symbol);
   if(eligible)
     {
      candidate.signal=AurumSignalKey(scope,PERIOD_M15,signal.candidate.bar_time,
                                      signal.candidate.kind,signal.candidate.action);
      candidate.bar=signal.candidate.bar_time;
      candidate.magic=InpRiskMagic;
      candidate.side=signal.candidate.action==SETUP_BUY ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
     }
   const int lock=FileOpen(anchor,FILE_READ|FILE_WRITE|FILE_BIN|FILE_COMMON);
   if(lock==INVALID_HANDLE)
      return "EXECUTION_LOCK_UNAVAILABLE";
   const long header=(long)AurumSignalHash(account+"|execution-v1");
   const int journal=AurumOpenExecutionJournal(lock,journal_path,header,account,_Symbol,InpRiskMagic,
                                             TimeTradeServer(),provision);
   string status="EXECUTION_STATE_UNAVAILABLE";
   if(journal!=INVALID_HANDLE)
     {
      if(provision)
        {
         AurumExecutionRecord latest,symbol_fill;
         bool seen;
         if(AurumReadExecutions(journal,header,candidate,latest,symbol_fill,seen) &&
            (latest.signal==0 || latest.magic==InpRiskMagic) && AurumDemoAccount() &&
            AurumExecutionAccount()==account)
            status="EXECUTION_STATE_READY";
        }
      else
         status=ProcessDemoJournal(lock,journal,header,account,scope,candidate,manage);
      FileClose(journal);
     }
   FileClose(lock);
   return status;
  }

void RecordExecutionAlert(const string status)
  {
   const bool critical=status=="EXECUTION_PROTECTION_MISSING" || status=="EXECUTION_STATE_UNAVAILABLE" ||
                       status=="EXECUTION_STATE_MISSING" ||
                       status=="EXECUTION_OWNERSHIP_UNKNOWN" || status=="EXECUTION_RETRY_BROKER_EVIDENCE" ||
                        status=="EXECUTION_MAGIC_CHANGED" || status=="POSITION_STATE_UNAVAILABLE" ||
                        status=="POSITION_OWNERSHIP_UNKNOWN" || status=="POSITION_BASIS_UNAVAILABLE";
   if(!critical)
      return;
   const string scope=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol);
   const datetime now=TimeGMT();
   if(AurumAuditAlertDue(scope,status,now,InpAuditAlertCooldownSeconds))
     {
      Print("CRITICAL | ",status," | symbol=",_Symbol);
      AurumAuditEvent event;
      AurumAuditInit(event,"alert","CRITICAL",status,"ACTIVE");
      AurumAuditWriteChecked(event,scope=="" ? "unknown" : scope,IntegerToString(now));
     }
  }

void CheckDemoTick(const string scope,const AurumSignalResult &signal,const bool eligible)
  {
   if(InpSignalOnly || !InpEnableAutoTrade || !InpDemoOnly || InpEmergencyKillSwitch)
      return;
   const datetime now=TimeTradeServer();
   if(now==LastExecutionCheck)
      return;
   LastExecutionCheck=now;
   ExecutionStatus=RunDemoExecution(scope,signal,eligible,false,true);
   if(eligible && ExecutionStatus!="" && ExecutionStatus!="EXECUTION_FILL_RECONCILED" &&
      ExecutionStatus!="EXECUTION_NO_FILL_CONFIRMED" && ExecutionStatus!="EXECUTION_CHECK_REJECTED" &&
      ExecutionStatus!="EXECUTION_REJECTED")
     {
      const string key=signal.signal_id+"|"+ExecutionStatus;
      if(key!=LastAuditRejection)
        {
         AurumAuditEvent event;
         const bool pending=StringFind(ExecutionStatus,"PENDING")>=0 ||
                            ExecutionStatus=="EXECUTION_RETRY_WAIT_QUOTE" ||
                            ExecutionStatus=="EXECUTION_DUPLICATE_SIGNAL";
         AurumAuditInit(event,"entry",pending ? "INFO" : "WARN",ExecutionStatus,pending ? "PENDING" : "BLOCKED");
         event.signal=signal.signal_id;
         if(AurumAuditWriteChecked(event,AurumExecutionAccount(),signal.signal_id))
            LastAuditRejection=key;
        }
     }
   RecordExecutionAlert(ExecutionStatus);
  }

string ChartHeader()
  {
   return StringFormat("Aurum v3 foundation\n%s\nSymbol: %s | Leverage aktual: 1:%I64d\n",
                       AurumExecutionPanelStatus(InpSignalOnly,InpEmergencyKillSwitch),
                       _Symbol,AccountInfoInteger(ACCOUNT_LEVERAGE));
  }

bool DashboardEnabled()
  {
   return InpDashboardSnapshot && !MQLInfoInteger(MQL_TESTER);
  }

string DashboardAccount(const bool connected)
  {
   string login="***",server="***",type="UNKNOWN";
   long leverage=0;
   if(connected)
     {
      login=AurumDashboardMask(IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN)));
      server=AurumDashboardMask(AccountInfoString(ACCOUNT_SERVER));
      leverage=AccountInfoInteger(ACCOUNT_LEVERAGE);
      switch((ENUM_ACCOUNT_TRADE_MODE)AccountInfoInteger(ACCOUNT_TRADE_MODE))
        {
         case ACCOUNT_TRADE_MODE_DEMO: type="DEMO"; break;
         case ACCOUNT_TRADE_MODE_CONTEST: type="CONTEST"; break;
         case ACCOUNT_TRADE_MODE_REAL: type="REAL"; break;
        }
     }
   return StringFormat("{\"login\":\"%s\",\"server\":\"%s\",\"type\":\"%s\",\"leverage\":%I64d}",
                       login,server,type,leverage);
  }

string DashboardHeader(const bool connected)
  {
   return "\"symbol\":"+AurumDashboardText(_Symbol)+",\"timeframe\":\"M15\",\"connected\":"+
          AurumDashboardBool(connected)+",\"account\":"+DashboardAccount(connected)+
          ",\"mode\":\""+(InpSignalOnly ? "SIGNAL_ONLY" : "DEMO_AUTO")+"\"";
  }

string DashboardSafety(const string news,const string spread,const string session,const string risk)
  {
   return "\"safety\":{\"kill_switch\":"+AurumDashboardBool(InpEmergencyKillSwitch)+
          ",\"news_required\":"+AurumDashboardBool(InpRequireNewsFilter)+
          ",\"news\":\""+news+"\",\"spread\":\""+spread+"\",\"session\":\""+session+
          "\",\"risk\":"+risk+"}";
  }

string DashboardAI(const string status,const string prediction="null")
  {
   return "\"ai\":{\"required\":"+AurumDashboardBool(InpRequireAI)+
          ",\"status\":\""+status+"\",\"prediction\":"+prediction+"}";
  }

void PublishDashboardWait(const string reason)
  {
   if(!DashboardEnabled())
      return;
   const bool connected=(bool)TerminalInfoInteger(TERMINAL_CONNECTED);
   DashboardDisconnected=!connected;
   DashboardScope=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol);
   DashboardSnapshot.Publish((long)TimeGMT(),DashboardScope+reason+AurumDashboardBool(connected),
                             DashboardHeader(connected)+
                             ",\"action\":\"WAIT\",\"reasons\":["+AurumDashboardText(reason)+
                             "],\"decision_utc\":null,\"expiry_utc\":null,\"plan\":null,\"market\":null,"+
                             DashboardAI("ML_NOT_EVALUATED")+","+
                             DashboardSafety(InpRequireNewsFilter ? "UNKNOWN" : "NOT_REQUIRED",
                                             "UNKNOWN","UNKNOWN","null"));
  }

string DashboardPlan(const AurumTradePlan &plan,const AurumPositionSize &size)
  {
   return "{\"entry\":"+AurumDashboardNumber(plan.entry)+",\"zone_low\":"+
          AurumDashboardNumber(plan.zone_low)+",\"zone_high\":"+AurumDashboardNumber(plan.zone_high)+
          ",\"sl\":"+AurumDashboardNumber(plan.stop_loss)+",\"tp\":"+AurumDashboardNumber(plan.take_profit)+
          ",\"rr\":"+AurumDashboardNumber(plan.net_rr)+",\"lots\":"+AurumDashboardNumber(size.volume)+
          ",\"risk\":"+AurumDashboardNumber(size.estimated_loss)+",\"margin\":"+
          AurumDashboardNumber(size.estimated_margin)+"}";
  }

string DashboardMarket(const AurumIndicatorSnapshot &snapshot,const AurumRegimeResult &regime,
                       const AurumSignalResult &signal,const AurumSetupResult &setup)
  {
   return "{\"regime\":\""+EnumToString(regime.regime)+"\",\"direction\":\""+EnumToString(regime.direction)+
          "\",\"setup\":\""+EnumToString(setup.kind)+"\",\"setup_status\":\""+EnumToString(setup.reason)+
          "\",\"score\":"+IntegerToString(signal.technical_score)+",\"frames\":{\"M15\":{\"ema_fast\":"+
          AurumDashboardNumber(snapshot.ema_m15_fast)+",\"ema_slow\":"+AurumDashboardNumber(snapshot.ema_m15_slow)+
          ",\"rsi\":"+AurumDashboardNumber(snapshot.rsi)+",\"macd\":"+AurumDashboardNumber(snapshot.macd_main)+
          ",\"adx\":"+AurumDashboardNumber(snapshot.adx)+",\"atr\":"+AurumDashboardNumber(snapshot.atr)+
          ",\"spread\":"+AurumDashboardNumber(snapshot.spread_price)+"},\"H1\":{\"ema_fast\":"+
          AurumDashboardNumber(snapshot.ema_h1_fast)+",\"ema_slow\":"+AurumDashboardNumber(snapshot.ema_h1_slow)+
          "},\"H4\":{\"ema_fast\":"+AurumDashboardNumber(snapshot.ema_h4_fast)+
          ",\"ema_slow\":"+AurumDashboardNumber(snapshot.ema_h4_slow)+"}}}";
  }

void PublishDashboardDecision(const string scope,const string action,const AurumSignalResult &signal,
                              const AurumIndicatorSnapshot &snapshot,const MqlTick &quote,
                              const AurumRegimeResult &regime,const AurumSetupResult &setup,
                              const AurumMarketSafety &market,const AurumAccountRiskResult &risk,
                              const AurumAIReading &ai,const AurumTradePlan &plan,const AurumPositionSize &size)
  {
   if(!DashboardEnabled())
      return;
   const long now=(long)TimeGMT();
   long bar_utc,offset;
   if(!TerminalInfoInteger(TERMINAL_CONNECTED))
     {
      PublishDashboardWait("MT5_DISCONNECTED");
      return;
     }
   if(scope=="" || scope!=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol) ||
      !AurumSignalUtc((long)TimeTradeServer(),now,(long)quote.time,(long)snapshot.m15_open,
                     (long)snapshot.decision_time,InpPlanMaxQuoteAgeSeconds,bar_utc,offset))
     {
      PublishDashboardWait("SNAPSHOT_CONTEXT_INVALID");
      return;
     }
   const bool directional=action!="WAIT";
   const long expiry=(long)PanelExpiry-offset;
   if(directional && (expiry<=now || (ai.status=="BRIDGE_VALID" && ai.utc_offset!=offset)))
     {
      PublishDashboardWait("SNAPSHOT_EXPIRED");
      return;
     }
   string reasons="[";
   for(int i=0;i<signal.reason_count;++i)
      reasons+=(i>0 ? "," : "")+AurumDashboardText(signal.reasons[i]);
   if(!directional && signal.reason_count==0)
      reasons+="\"NO_VALID_PLAN\"";
   const string risk_text="{\"daily\":\""+EnumToString(risk.daily)+"\",\"history\":\""+EnumToString(risk.history)+
                          "\",\"positions\":\""+EnumToString(risk.positions)+"\",\"entries\":\""+EnumToString(risk.entries)+
                          "\",\"cooldown\":\""+EnumToString(risk.cooldown)+"\"}";
   const string news=!InpRequireNewsFilter ? "NOT_REQUIRED" :
                     market.news==AURUM_NEWS_CLEAR ? "CLEAR" :
                     market.news==AURUM_NEWS_BLOCKED ? "BLOCKED" : "UNKNOWN";
   const bool ai_fresh=ai.status=="BRIDGE_VALID" && ai.utc_offset==offset && ai.prediction.expiry_utc>now;
   const string prediction=!ai_fresh ? "null" :
                           "{\"action\":\""+ai.prediction.action+"\",\"p_buy\":"+AurumDashboardNumber(ai.prediction.p_buy)+
                           ",\"p_sell\":"+AurumDashboardNumber(ai.prediction.p_sell)+
                           ",\"p_wait\":"+AurumDashboardNumber(ai.prediction.p_wait)+
                           ",\"model\":\""+InpAIModelVersion+"\",\"expiry_utc\":"+
                           IntegerToString(ai.prediction.expiry_utc)+"}";
   const string header=DashboardHeader(true);
   if(scope!=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol))
     {
      PublishDashboardWait("SIGNAL_ACCOUNT_CHANGED");
      return;
     }
   DashboardDisconnected=false;
   DashboardScope=scope;
   const string safety=DashboardSafety(news,market.spread_reason=="" ? "CLEAR" : market.spread_reason,
                                       market.session_reason=="" ? "CLEAR" : market.session_reason,risk_text);
   const string key=scope+action+reasons+IntegerToString(bar_utc)+IntegerToString(expiry)+ai.status+safety;
   DashboardSnapshot.Publish(now,key,header+",\"action\":\""+action+"\",\"reasons\":"+reasons+
                             "],\"decision_utc\":"+IntegerToString(bar_utc+900)+",\"expiry_utc\":"+
                             (directional ? IntegerToString(expiry) : "null")+",\"plan\":"+
                             (directional ? DashboardPlan(plan,size) : "null")+",\"market\":"+
                             DashboardMarket(snapshot,regime,signal,setup)+","+
                             DashboardAI(!ai_fresh && ai.status=="BRIDGE_VALID" ? "BRIDGE_STALE" : ai.status,prediction)+
                             ","+safety);
  }

void ExpireChartSignal()
  {
   if(PanelExpiry<=0)
      return;
   string reason="";
   if(!MQLInfoInteger(MQL_TESTER) && !TerminalInfoInteger(TERMINAL_CONNECTED))
      reason="MT5_DISCONNECTED";
   else if(PanelScope!=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol) ||
           iTime(_Symbol,PERIOD_M15,0)!=PanelBar)
      reason="SIGNAL_CONTEXT_CHANGED";
   else if(PanelAiExpiryUtc>0 &&
           (InpTesterReplaySha256=="" ? TimeGMT() : TimeCurrent()-InpTesterReplayServerOffsetMinutes*60)>=PanelAiExpiryUtc)
      reason="BRIDGE_STALE";
   else if(TimeTradeServer()<=0 || TimeTradeServer()>=PanelExpiry)
      reason="PLAN_EXPIRED";
   if(reason!="")
     {
      PanelExpiry=0;
      AurumSignalResult signal;
      ZeroMemory(signal);
      signal.signal_id=PanelAuditSignal;
      const string scope=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol);
      if(scope==PanelScope)
         RecordAuditDecision(scope,PanelBar,PanelAuditBarUtc,"WAIT",reason,signal,
                             reason=="BRIDGE_STALE" ? reason : "");
      Comment(ChartHeader(),"WAIT | ",reason);
      PublishDashboardWait(reason);
     }
  }

void OnTick()
  {
   PanelExpiry=0;
   const string header=ChartHeader();
   const string scope=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol);
   AurumAccountRiskResult account_risk;
   AccountRisk.Read(_Symbol,RiskSettings,InpEmergencyKillSwitch,account_risk);
   if(InpEmergencyKillSwitch || (!MQLInfoInteger(MQL_TESTER) && !TerminalInfoInteger(TERMINAL_CONNECTED)))
     {
      TerminalCalendar.Invalidate();
      AurumSignalResult empty;
      ZeroMemory(empty);
      RecordAuditDecision(scope,iTime(_Symbol,PERIOD_M15,0),0,"WAIT",
                          InpEmergencyKillSwitch ? "KILL_SWITCH" : "MT5_DISCONNECTED",empty,"");
      Comment(header,InpEmergencyKillSwitch ? "WAIT | KILL_SWITCH" : AurumFoundationStatus(InpSignalOnly));
      PublishDashboardWait(InpEmergencyKillSwitch ? "KILL_SWITCH" : "MT5_DISCONNECTED");
      return;
     }
   if(!InpSignalOnly && !AurumDemoAccount())
     {
      AurumSignalResult empty;
      ZeroMemory(empty);
      RecordAuditDecision(scope,iTime(_Symbol,PERIOD_M15,0),0,"WAIT","EXECUTION_DEMO_REQUIRED",empty,"");
      Comment(header,"WAIT | EXECUTION_DEMO_REQUIRED");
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
   ZeroMemory(history);
   MqlTick quote;
   if(!SymbolInfoTick(_Symbol,quote))
      ZeroMemory(quote);
   ZeroMemory(setup);
   AurumIndicatorStatus setup_status=status;
   if(status==INDICATORS_READY)
      setup_status=ReadSetup(snapshot,regime,history,quote,setup);

   AurumSignalResult signal;
   const string latest_scope=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol);
   if(scope!=latest_scope)
     {
      ZeroMemory(signal);
      RecordAuditDecision(latest_scope,0,0,"WAIT","SIGNAL_ACCOUNT_CHANGED",signal,"");
      Comment(header,"WAIT | SIGNAL_ACCOUNT_CHANGED");
      PublishDashboardWait("SIGNAL_ACCOUNT_CHANGED");
      return;
     }
   AurumMarketSafety market;
   ReadEntryMarketSafety(scope,status==INDICATORS_READY,snapshot,quote,market);
   AurumEvaluateSignal(status,snapshot,RegimeSettings,regime,setup_status,setup,scope,
                        InpRequireNewsFilter,signal,
                        market.news,market.session_reason,market.spread_reason);
   AurumAIReading ai;
   if(status!=INDICATORS_READY)
     {
      ReadEntryAI(scope,false,snapshot,quote,ai);
      ApplyEntryAI(ai,signal);
      CheckDemoTick(scope,signal,false);
      AurumAddAccountRiskBlocks(account_risk,signal);
      RecordTesterReplay(ai,"WAIT",signal);
      RecordAuditDecision(scope,iTime(_Symbol,PERIOD_M15,0),0,"WAIT",
                          signal.reason_count>0 ? signal.reasons[0] : "INDICATORS_NOT_READY",signal,ai.status);
      Comment(header,SignalReasons("WAIT",signal),"\n",SignalAIText(ai),regime_line,
              PositionStatus=="" ? "" : "\n"+PositionStatus);
      PublishDashboardWait(EnumToString(status));
      return;
     }
   AurumTradePlan plan;
   ZeroMemory(plan);
   const AurumPlanStatus plan_status=ReadTradePlan(snapshot,signal,history,quote,plan);
   AurumPositionSize size;
   ZeroMemory(size);
   const AurumSizingStatus sizing_status=plan_status==PLAN_VALID
                                       ? ReadPositionSize(signal,plan,size) : SIZING_NOT_EVALUATED;
   ReadEntryAI(scope,true,snapshot,quote,ai);
   if(AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol)!=scope ||
      iTime(_Symbol,PERIOD_M15,0)!=snapshot.decision_time ||
      (plan_status==PLAN_VALID && TimeTradeServer()>=plan.expires_at))
     {
      CheckDemoTick(scope,signal,false);
      RecordTesterReplay(ai,"WAIT",signal,"PLAN_CONTEXT_CHANGED");
      AurumSignalResult empty;
      ZeroMemory(empty);
      const string current_scope=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol);
      RecordAuditDecision(current_scope,0,0,"WAIT","PLAN_CONTEXT_CHANGED",empty,"");
      Comment(header,"WAIT | PLAN_CONTEXT_CHANGED");
      PublishDashboardWait("PLAN_CONTEXT_CHANGED");
      return;
     }
   ApplyEntryAI(ai,signal);
   if(plan_status!=PLAN_VALID && plan_status!=PLAN_NOT_EVALUATED)
      AurumAddSignalBlock(signal,EnumToString(plan_status));
   if(sizing_status!=SIZING_VALID && sizing_status!=SIZING_NOT_EVALUATED)
      AurumAddSignalBlock(signal,EnumToString(sizing_status));
   AurumAddAccountRiskBlocks(account_risk,signal);

   const string action=AurumDecisionAction(signal,plan_status==PLAN_VALID,sizing_status==SIZING_VALID);
   long audit_bar_utc=0,audit_utc_offset=0;
   AurumSignalUtc((long)TimeTradeServer(),(long)TimeGMT(),(long)quote.time,(long)snapshot.m15_open,
                  (long)snapshot.decision_time,InpPlanMaxQuoteAgeSeconds,audit_bar_utc,audit_utc_offset);
   RecordAuditDecision(scope,snapshot.decision_time,audit_bar_utc,action,
                       signal.reason_count>0 ? signal.reasons[0] : (action=="WAIT" ? "NO_VALID_PLAN" : "SIGNAL_READY"),
                       signal,ai.status);
   RecordTesterReplay(ai,action,signal);
   if(InpEnableAutoTrade)
      CheckDemoTick(scope,signal,action!="WAIT");
   if(action!="WAIT")
     {
      PanelScope=scope;
      PanelBar=snapshot.decision_time;
      PanelAuditBarUtc=audit_bar_utc;
      PanelAuditSignal=signal.signal_id;
      PanelExpiry=plan.expires_at;
      PanelAiExpiryUtc=ai.status=="BRIDGE_VALID" ? ai.prediction.expiry_utc : 0;
      const datetime model_expiry_server=(datetime)(PanelAiExpiryUtc+ai.utc_offset);
      if(PanelAiExpiryUtc>0 && model_expiry_server<PanelExpiry)
         PanelExpiry=model_expiry_server;
     }

   const string expiry=PanelExpiry>0 ?
                       "\nSignal valid until (server): "+TimeToString(PanelExpiry,TIME_DATE|TIME_SECONDS) : "";
   const string candidate=SignalCandidate(signal,"\n");
   const string plan_text=TradePlanText(signal,plan_status,plan);
   const string size_text=PositionSizeText(sizing_status,size);
   RecordSignalDiagnostic(scope,signal,action,plan_text+(size_text=="" ? "" : " | "+size_text));
   Comment(header,SignalReasons(action,signal),expiry,"\n",SignalAIText(ai),regime_line,
           "\nDecision M15 (server): ",TimeToString(snapshot.decision_time,TIME_DATE|TIME_SECONDS),
           plan_text=="" ? "" : "\n"+plan_text,
           size_text=="" ? "" : "\n"+size_text,
           ExecutionStatus=="" ? "" : "\nExecution: "+ExecutionStatus,
           PositionStatus=="" ? "" : "\n"+PositionStatus,
           candidate=="" ? "" : "\n"+candidate,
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
   ExpireChartSignal();
   if(action=="WAIT" || PanelExpiry>0)
      PublishDashboardDecision(scope,action,signal,snapshot,quote,regime,setup,market,account_risk,ai,plan,size);
  }

void OnTrade()
  {
   AccountRisk.InvalidateHistory();
  }

void OnTradeTransaction(const MqlTradeTransaction &transaction,const MqlTradeRequest &request,
                        const MqlTradeResult &result)
  {
   if(transaction.type!=TRADE_TRANSACTION_REQUEST)
     {
      AccountRisk.InvalidateHistory();
      LastExecutionCheck=0;
      return;
     }
   if(InpEnableAutoTrade && AurumDemoAccount() && request.action==TRADE_ACTION_DEAL &&
      request.symbol==_Symbol && request.magic==(ulong)InpRiskMagic &&
      LastSubmittedSignal!="" && request.comment==LastSubmittedSignal)
     {
      LastExecutionCheck=0;
      PrintFormat("DEMO_EXECUTION_TRANSACTION | signal=%s | request=%u | retcode=%u | external=%d | order=%I64u | deal=%I64u",
                  request.comment,result.request_id,result.retcode,result.retcode_external,result.order,result.deal);
     }
  }

void OnTimer()
  {
   ExpireChartSignal();
   if(DashboardEnabled())
     {
      const bool connected=(bool)TerminalInfoInteger(TERMINAL_CONNECTED);
      if(!connected && !DashboardDisconnected)
         PublishDashboardWait("MT5_DISCONNECTED");
      else if(connected && DashboardDisconnected)
         PublishDashboardWait("WAITING_FOR_TICK");
      else if(connected && DashboardScope!=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),
                                                           AccountInfoString(ACCOUNT_SERVER),_Symbol))
         PublishDashboardWait("SIGNAL_ACCOUNT_CHANGED");
     }
   const bool connected=TerminalInfoInteger(TERMINAL_CONNECTED);
   const string audit_scope=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol);
   AurumAuditEvent heartbeat;
   AurumAuditInit(heartbeat,"telemetry",connected ? "INFO" : "WARN",
                  connected ? "TERMINAL_CONNECTED" : "MT5_DISCONNECTED",connected ? "READY" : "OFFLINE");
   AurumAuditWriteChecked(heartbeat,audit_scope=="" ? "unknown" : audit_scope,IntegerToString((long)TimeGMT()/60));
   const bool refresh_calendar=InpRequireNewsFilter && !MQLInfoInteger(MQL_TESTER);
   if(refresh_calendar && !InpEmergencyKillSwitch)
     {
      const string scope=AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),_Symbol);
      TerminalCalendar.Refresh(scope,TimeTradeServer(),MarketSettings);
     }
   AurumSignalResult empty;
   ZeroMemory(empty);
   if(InpProvisionDemoExecutionState && !ProvisionReady && InpSignalOnly && !InpEnableAutoTrade)
     {
      ExecutionStatus=RunDemoExecution("",empty,false,true);
      RecordExecutionAlert(ExecutionStatus);
      if(ExecutionStatus=="EXECUTION_STATE_READY")
        {
         Print("DEMO_EXECUTION | EXECUTION_STATE_READY");
         ProvisionReady=true;
        }
      return;
     }
   if(!InpEnableAutoTrade)
      return;
   const string status=RunDemoExecution("",empty,false);
   RecordExecutionAlert(status);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   Indicators.Release();
   DashboardSnapshot.Close();
   Comment("");
  }
