#ifndef AURUM_POSITION_MANAGEMENT_MQH
#define AURUM_POSITION_MANAGEMENT_MQH

#include <Aurum/DemoExecution.mqh>

struct AurumPositionSettings
  {
   double break_even_r;
   double trailing_r;
   double trailing_atr;
   bool partial_enabled;
   double partial_r;
   double partial_fraction;
   double cost_price;
   int quote_age;
  };

struct AurumManagedPosition
  {
   ulong ticket;
   ulong identifier;
   long type;
   long updated_msc;
   double open_price;
   double stop;
   double target;
   double volume;
  };

struct AurumPositionBasis
  {
   ulong order;
   double entry_price;
   double initial_stop;
   double reduced;
   ulong partial_order;
   double partial_volume;
   long partial_first_msc;
  };

struct AurumPositionTrail
  {
   double atr;
   double close;
   double low;
   double high;
   datetime bar_close;
  };

bool AurumValidPositionSettings(const AurumPositionSettings &settings)
  {
   return AurumPositiveNumber(settings.break_even_r) && AurumPositiveNumber(settings.trailing_r) &&
          settings.trailing_r>=settings.break_even_r && AurumPositiveNumber(settings.trailing_atr) &&
          AurumPositiveNumber(settings.partial_r) && settings.partial_r>=settings.break_even_r &&
          AurumPositiveNumber(settings.partial_fraction) && settings.partial_fraction<1 &&
          MathIsValidNumber(settings.cost_price) && settings.cost_price>=0 && settings.cost_price<EMPTY_VALUE &&
          settings.quote_age>0 && settings.quote_age<=PeriodSeconds(PERIOD_M15);
  }

bool AurumReadManagedPosition(const ulong ticket,const string symbol,const long magic,AurumManagedPosition &position)
  {
   ResetLastError();
   if(ticket==0 || !PositionSelectByTicket(ticket) || PositionGetString(POSITION_SYMBOL)!=symbol ||
      PositionGetInteger(POSITION_MAGIC)!=magic)
      return false;
   const long identifier=PositionGetInteger(POSITION_IDENTIFIER);
   position.ticket=ticket;
   position.identifier=(ulong)identifier;
   position.type=PositionGetInteger(POSITION_TYPE);
   position.updated_msc=PositionGetInteger(POSITION_TIME_UPDATE_MSC);
   position.open_price=PositionGetDouble(POSITION_PRICE_OPEN);
   position.stop=PositionGetDouble(POSITION_SL);
   position.target=PositionGetDouble(POSITION_TP);
   position.volume=PositionGetDouble(POSITION_VOLUME);
   return GetLastError()==0 && identifier>0 && position.updated_msc>0 &&
          (position.type==POSITION_TYPE_BUY || position.type==POSITION_TYPE_SELL) &&
          AurumPositiveNumber(position.open_price) && AurumPositiveNumber(position.volume);
  }

string AurumPartialComment(const ulong position_id)
  {
   return StringFormat("AP1-%I64u",position_id);
  }

bool AurumReadPositionBasis(const string symbol,const long magic,const AurumManagedPosition &position,
                            AurumPositionBasis &basis)
  {
   ZeroMemory(basis);
   ResetLastError();
   if(!HistorySelectByPosition(position.identifier))
      return false;
   const bool buy=position.type==POSITION_TYPE_BUY;
   const long side=buy ? DEAL_TYPE_BUY : DEAL_TYPE_SELL;
   const string comment=AurumPartialComment(position.identifier);
   double opened=0, weighted_price=0;
   const int deals=HistoryDealsTotal();
   for(int index=0;index<deals;++index)
     {
      const ulong deal=HistoryDealGetTicket(index);
      if(deal==0 || HistoryDealGetInteger(deal,DEAL_POSITION_ID)!=(long)position.identifier ||
         HistoryDealGetString(deal,DEAL_SYMBOL)!=symbol)
         return false;
      const long order=HistoryDealGetInteger(deal,DEAL_ORDER);
      const long entry=HistoryDealGetInteger(deal,DEAL_ENTRY);
      const long direction=HistoryDealGetInteger(deal,DEAL_TYPE);
      const double volume=HistoryDealGetDouble(deal,DEAL_VOLUME);
      if(order<=0 || !AurumPositiveNumber(volume))
         return false;
      if(entry==DEAL_ENTRY_IN && direction==side)
        {
         const double price=HistoryDealGetDouble(deal,DEAL_PRICE);
         const double stop=HistoryDealGetDouble(deal,DEAL_SL);
         if(HistoryDealGetInteger(deal,DEAL_MAGIC)!=magic || !AurumPositiveNumber(price) || !AurumPositiveNumber(stop) ||
            (basis.order!=0 && (basis.order!=(ulong)order || basis.initial_stop!=stop)))
            return false;
         basis.order=(ulong)order;
         basis.initial_stop=stop;
         opened+=volume;
         weighted_price+=volume*price;
        }
      else if(entry==DEAL_ENTRY_OUT && direction==(buy ? DEAL_TYPE_SELL : DEAL_TYPE_BUY))
        {
         basis.reduced+=volume;
         if(HistoryDealGetInteger(deal,DEAL_MAGIC)==magic && HistoryOrderGetString((ulong)order,ORDER_COMMENT)==comment)
           {
            const long state=HistoryOrderGetInteger((ulong)order,ORDER_STATE);
            const long deal_msc=HistoryDealGetInteger(deal,DEAL_TIME_MSC);
            if((basis.partial_order!=0 && basis.partial_order!=(ulong)order) ||
               HistoryOrderGetInteger((ulong)order,ORDER_POSITION_ID)!=(long)position.identifier ||
               state!=ORDER_STATE_FILLED || deal_msc<=0)
               return false;
            basis.partial_order=(ulong)order;
            basis.partial_volume+=volume;
            if(basis.partial_first_msc==0 || deal_msc<basis.partial_first_msc)
               basis.partial_first_msc=deal_msc;
           }
        }
      else
         return false;
     }
   if(GetLastError()!=0 || basis.order==0 || !AurumPositiveNumber(opened) ||
      MathAbs(opened-basis.reduced-position.volume)>opened*1e-8 ||
      !AurumPositiveNumber(weighted_price) ||
      HistoryOrderGetInteger(basis.order,ORDER_POSITION_ID)!=(long)position.identifier ||
      HistoryOrderGetInteger(basis.order,ORDER_MAGIC)!=magic ||
      HistoryOrderGetString(basis.order,ORDER_SYMBOL)!=symbol ||
      HistoryOrderGetInteger(basis.order,ORDER_TYPE)!=(buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL))
      return false;
   const long entry_state=HistoryOrderGetInteger(basis.order,ORDER_STATE);
   const double ordered=HistoryOrderGetDouble(basis.order,ORDER_VOLUME_INITIAL);
   const double unfilled=HistoryOrderGetDouble(basis.order,ORDER_VOLUME_CURRENT);
   const double order_stop=HistoryOrderGetDouble(basis.order,ORDER_SL);
   const double order_target=HistoryOrderGetDouble(basis.order,ORDER_TP);
   const double point=SymbolInfoDouble(symbol,SYMBOL_POINT);
   basis.entry_price=weighted_price/opened;
   return GetLastError()==0 && (entry_state==ORDER_STATE_FILLED || entry_state==ORDER_STATE_CANCELED) &&
          AurumPositiveNumber(ordered) && MathIsValidNumber(unfilled) && unfilled>=0 &&
          MathAbs(ordered-unfilled-opened)<=ordered*1e-8 &&
          AurumPositiveNumber(point) && AurumPositiveNumber(basis.entry_price) &&
          MathAbs(basis.entry_price-position.open_price)<=point*0.5+4*DBL_EPSILON*position.open_price &&
          order_stop==basis.initial_stop && AurumPositiveNumber(order_target) &&
          (buy ? basis.initial_stop<basis.entry_price : basis.initial_stop>basis.entry_price);
  }

bool AurumPositionBroker(const string symbol,AurumPlanBroker &broker)
  {
   return SymbolInfoDouble(symbol,SYMBOL_POINT,broker.point) && AurumPositiveNumber(broker.point) &&
          SymbolInfoDouble(symbol,SYMBOL_TRADE_TICK_SIZE,broker.tick_size) && AurumPositiveNumber(broker.tick_size) &&
          SymbolInfoInteger(symbol,SYMBOL_TRADE_STOPS_LEVEL,broker.stops_points) && broker.stops_points>=0 &&
          SymbolInfoInteger(symbol,SYMBOL_TRADE_FREEZE_LEVEL,broker.freeze_points) && broker.freeze_points>=0 &&
          MathIsValidNumber(broker.stops_points*broker.point) &&
          MathIsValidNumber(broker.freeze_points*broker.point);
  }

bool AurumPositionQuote(const MqlTick &quote,const datetime now,const int max_age)
  {
   return quote.time>0 && quote.time_msc/1000==quote.time && now>=quote.time && now-quote.time<=max_age &&
          AurumPositiveNumber(quote.bid) && AurumPositiveNumber(quote.ask) && quote.ask>=quote.bid;
  }

double AurumPositionProgress(const AurumManagedPosition &position,const AurumPositionBasis &basis,const MqlTick &quote)
  {
   const bool buy=position.type==POSITION_TYPE_BUY;
   const double gain=buy ? quote.bid-basis.entry_price : basis.entry_price-quote.ask;
   const double rounding=4.0*DBL_EPSILON*basis.entry_price;
   return (gain+rounding)/MathAbs(basis.entry_price-basis.initial_stop);
  }

bool AurumPositionOutsideFreeze(const AurumManagedPosition &position,const AurumPlanBroker &broker,const MqlTick &quote)
  {
   const int side=position.type==POSITION_TYPE_BUY ? 1 : -1;
   const double exit=side>0 ? quote.bid : -quote.ask;
   const double freeze=broker.freeze_points*broker.point;
   const double epsilon=8.0*DBL_EPSILON*MathAbs(exit);
   return exit-side*position.stop>freeze+epsilon && side*position.target-exit>freeze+epsilon;
  }

double AurumBreakeven(const int side,const double entry_price,const AurumPositionSettings &settings,
                      const AurumPlanBroker &broker)
  {
   return side*AurumPlanGrid(side*entry_price+MathMax(broker.tick_size,settings.cost_price),broker.tick_size,true);
  }

double AurumManagedStop(const AurumManagedPosition &position,const double entry_price,
                        const AurumPositionSettings &settings,
                        const AurumPlanBroker &broker,const MqlTick &quote,const AurumPositionTrail &trail,
                        const double progress)
  {
   if(!MathIsValidNumber(progress) || progress<settings.break_even_r)
      return 0;
   const int side=position.type==POSITION_TYPE_BUY ? 1 : -1;
   const double exit=side>0 ? quote.bid : -quote.ask;
   const double breakeven=side*AurumBreakeven(side,entry_price,settings,broker);
   if(!AurumPositiveNumber(side*breakeven))
      return 0;
   double desired=breakeven;
   if(progress>=settings.trailing_r && AurumPositiveNumber(trail.atr) &&
      AurumPositiveNumber(trail.close) && AurumPositiveNumber(trail.low) && AurumPositiveNumber(trail.high) &&
      trail.low<=trail.close && trail.close<=trail.high && trail.bar_close>0 &&
      quote.time>=trail.bar_close && quote.time-trail.bar_close<PeriodSeconds(PERIOD_M15))
     {
      const double offset=side>0 ? 0 : quote.ask-quote.bid;
      const double swing=(side>0 ? trail.low : -trail.high)-offset;
      const double atr_stop=side*trail.close-offset-settings.trailing_atr*trail.atr;
      if(MathIsValidNumber(atr_stop))
        {
         const double trailing=AurumPlanGrid(MathMin(swing,atr_stop),broker.tick_size,false);
         if(AurumPositiveNumber(side*trailing))
            desired=MathMax(breakeven,trailing);
        }
     }
   const double epsilon=8.0*DBL_EPSILON*MathAbs(exit);
   const double stops=broker.stops_points*broker.point;
   const double freeze=broker.freeze_points*broker.point;
   const double maximum=AurumPlanGrid(exit-MathMax(stops,freeze+2*epsilon),broker.tick_size,false);
   if(!AurumPositiveNumber(side*maximum) || maximum+epsilon<breakeven ||
      side*position.target-exit+epsilon<stops)
      return 0;
   desired=MathMin(desired,MathMax(maximum,breakeven));
   if(!AurumPositiveNumber(side*desired) || desired-side*position.stop<=epsilon ||
      exit-desired<=freeze+epsilon || exit-desired+epsilon<stops)
      return 0;
   return side*desired;
  }

double AurumPartialVolume(const double volume,const double fraction,const double minimum,
                          const double maximum,const double step)
  {
   if(!AurumPositiveNumber(volume) || !AurumPositiveNumber(fraction) || fraction>=1 ||
      !AurumPositiveNumber(minimum) || !AurumPositiveNumber(maximum) || maximum<minimum ||
      !AurumPositiveNumber(step))
      return 0;
   const double grid=AurumPlanGrid(volume,step,false);
   const double tolerance=step*1e-8;
   if(MathAbs(grid-volume)>tolerance)
      return 0;
   const double close=AurumPlanGrid(volume*fraction,step,false);
   return AurumPositiveNumber(close) && close+tolerance>=minimum && close<=maximum+tolerance &&
          volume-close+tolerance>=minimum && close<volume ? close : 0;
  }

bool AurumPartialRequest(const string symbol,const long magic,const int deviation,const MqlTick &quote,
                         const AurumManagedPosition &position,const double fraction,MqlTradeRequest &request)
  {
   long execution,fill;
   double minimum,maximum,step;
   if(AccountInfoInteger(ACCOUNT_MARGIN_MODE)!=ACCOUNT_MARGIN_MODE_RETAIL_HEDGING ||
      !SymbolInfoInteger(symbol,SYMBOL_TRADE_EXEMODE,execution) ||
      !SymbolInfoInteger(symbol,SYMBOL_FILLING_MODE,fill) ||
      !SymbolInfoDouble(symbol,SYMBOL_VOLUME_MIN,minimum) ||
      !SymbolInfoDouble(symbol,SYMBOL_VOLUME_MAX,maximum) ||
      !SymbolInfoDouble(symbol,SYMBOL_VOLUME_STEP,step))
      return false;
   const double volume=AurumPartialVolume(position.volume,fraction,minimum,maximum,step);
   const bool quoted=execution==SYMBOL_TRADE_EXECUTION_REQUEST || execution==SYMBOL_TRADE_EXECUTION_INSTANT;
   // FOK prevents a broker from leaving a remainder smaller than the minimum volume.
   if(volume<=0 || (!quoted && execution!=SYMBOL_TRADE_EXECUTION_MARKET && execution!=SYMBOL_TRADE_EXECUTION_EXCHANGE) ||
      (!quoted && (fill&SYMBOL_FILLING_FOK)==0))
      return false;
   const bool buy=position.type==POSITION_TYPE_BUY;
   request.action=TRADE_ACTION_DEAL;
   request.symbol=symbol;
   request.position=position.ticket;
   request.magic=(ulong)magic;
   request.type=buy ? ORDER_TYPE_SELL : ORDER_TYPE_BUY;
   request.volume=volume;
   request.price=buy ? quote.bid : quote.ask;
   request.deviation=(ulong)deviation;
   request.type_filling=ORDER_FILLING_FOK;
   request.comment=AurumPartialComment(position.identifier);
   return true;
  }

bool AurumPositionContextMatches(const string account,const string symbol,const long magic,
                                 const AurumManagedPosition &position,const MqlTick &quote,const int max_age)
  {
   AurumManagedPosition current;
   MqlTick tick;
   return AurumDemoTradingAllowed() && AurumExecutionAccount()==account &&
          AurumReadManagedPosition(position.ticket,symbol,magic,current) &&
          current.identifier==position.identifier && current.type==position.type &&
          current.updated_msc==position.updated_msc && current.open_price==position.open_price &&
          current.stop==position.stop && current.target==position.target && current.volume==position.volume &&
          SymbolInfoTick(symbol,tick) && AurumPositionQuote(tick,TimeTradeServer(),max_age) &&
          tick.time_msc==quote.time_msc && tick.bid==quote.bid && tick.ask==quote.ask &&
          AurumExecutionAccount()==account;
  }

bool AurumPositionOrderClear(const string symbol,const ulong position_id)
  {
   const long mode=AccountInfoInteger(ACCOUNT_MARGIN_MODE);
   if(mode!=ACCOUNT_MARGIN_MODE_RETAIL_HEDGING && mode!=ACCOUNT_MARGIN_MODE_RETAIL_NETTING &&
      mode!=ACCOUNT_MARGIN_MODE_EXCHANGE)
      return false;
   const int count=OrdersTotal();
   ResetLastError();
   for(int index=0;index<count;++index)
     {
      if(OrderGetTicket(index)==0)
         return false;
      if(OrderGetString(ORDER_SYMBOL)==symbol &&
         (mode!=ACCOUNT_MARGIN_MODE_RETAIL_HEDGING || OrderGetInteger(ORDER_POSITION_ID)==(long)position_id))
         return false;
     }
   return GetLastError()==0 && OrdersTotal()==count;
  }

bool AurumPositionDefinitiveReject(const MqlTradeResult &result)
  {
   return result.order==0 && result.deal==0 && result.retcode_external==0 &&
          (result.retcode==TRADE_RETCODE_FROZEN || result.retcode==TRADE_RETCODE_PRICE_OFF ||
           AurumExecutionResponse(result.retcode,0,0,1)!=EXEC_AWAITING);
  }

bool AurumStopObserved(const AurumManagedPosition &position,const double stop)
  {
   const double tolerance=4*DBL_EPSILON*MathAbs(stop);
   return AurumPositiveNumber(position.stop) &&
          (position.type==POSITION_TYPE_BUY ? position.stop+tolerance>=stop : position.stop-tolerance<=stop);
  }

#ifdef __MQL5__
#include <Aurum/AuditJournal.mqh>

void AurumAuditPosition(const string account,const ulong signal,const AurumManagedPosition &position,
                        const AurumPositionIntent &intent,const string reason,const string result,
                        const uint retcode=0)
  {
   AurumAuditEvent event;
   AurumAuditInit(event,"position",result=="REJECTED" ? "WARN" : "INFO",reason,result);
   event.signal=AurumExecutionSignalId(signal);
   event.order=intent.entry_order;
   event.ticket=position.ticket;
   event.position=position.identifier;
   event.retcode=retcode;
   if(intent.action==POSITION_STOP_PENDING || intent.action==POSITION_STOP_SETTLED)
     {
      event.sl_before=result=="CONFIRMED" ? 0 : position.stop;
      event.sl_after=result=="CONFIRMED" ? position.stop : intent.value;
     }
   AurumAuditWriteChecked(event,account,StringFormat("%I64u|%I64d",position.identifier,intent.quote_msc));
  }
#endif

string AurumDispatchPositionAction(const int lock,const string account,const long magic,const ulong opening_signal,
                                   const AurumManagedPosition &position,const MqlTick &quote,const int max_age,
                                   MqlTradeRequest &request,AurumPositionIntent &intent,bool &entry_safe)
  {
   const bool partial=intent.action==POSITION_PARTIAL_PENDING;
   if(request.position!=position.ticket || request.magic!=(ulong)magic ||
      (partial ? (request.action!=TRADE_ACTION_DEAL || request.volume!=intent.value ||
                  request.type!=(position.type==POSITION_TYPE_BUY ? ORDER_TYPE_SELL : ORDER_TYPE_BUY) ||
                  request.volume>=position.volume || request.comment!=AurumPartialComment(position.identifier)) :
                 (intent.action!=POSITION_STOP_PENDING || request.action!=TRADE_ACTION_SLTP ||
                  request.sl!=intent.value || request.tp!=position.target ||
                  (position.type==POSITION_TYPE_BUY ? request.sl<=position.stop : request.sl>=position.stop))))
     {
      entry_safe=false;
      return "POSITION_REQUEST_INVALID";
     }
   MqlTradeCheckResult check;
   ZeroMemory(check);
   if(!AurumPositionOrderClear(request.symbol,position.identifier) ||
      !AurumPositionContextMatches(account,request.symbol,magic,position,quote,max_age))
      return "POSITION_CONTEXT_CHANGED";
   if(!OrderCheck(request,check) || (check.retcode!=0 && check.retcode!=TRADE_RETCODE_DONE))
     {
      PrintFormat("POSITION_CHECK_REJECTED | ticket=%I64u | action=%d | retcode=%u",
                  position.ticket,(int)intent.action,check.retcode);
#ifdef __MQL5__
      AurumAuditPosition(account,opening_signal,position,intent,"POSITION_CHECK_REJECTED","REJECTED",check.retcode);
#endif
      return "POSITION_CHECK_REJECTED";
     }
   entry_safe=false;
   if(!AurumAppendPositionIntent(lock,intent))
      return "POSITION_STATE_UNAVAILABLE";
   if(!AurumPositionOrderClear(request.symbol,position.identifier) ||
      !AurumPositionContextMatches(account,request.symbol,magic,position,quote,max_age) ||
      (partial && AccountInfoInteger(ACCOUNT_MARGIN_MODE)!=ACCOUNT_MARGIN_MODE_RETAIL_HEDGING))
     {
      intent.action=partial ? POSITION_PARTIAL_SETTLED : POSITION_STOP_SETTLED;
      entry_safe=AurumExecutionAccount()==account && AurumAppendPositionIntent(lock,intent);
      return entry_safe ? "POSITION_CONTEXT_CHANGED" : "POSITION_STATE_UNAVAILABLE";
     }
   MqlTradeResult result;
   ZeroMemory(result);
   ResetLastError();
   const bool submitted=OrderSend(request,result);
   const int error=GetLastError();
   PrintFormat("POSITION_RESPONSE | ticket=%I64u | action=%d | old_sl=%.8f | requested=%.8f | call=%d | error=%d | retcode=%u | external=%d | order=%I64u | deal=%I64u",
               position.ticket,(int)intent.action,position.stop,intent.value,(int)submitted,error,result.retcode,
               result.retcode_external,result.order,result.deal);
   if(AurumExecutionAccount()!=account)
      return "POSITION_CONTEXT_CHANGED";
#ifdef __MQL5__
   const bool rejected=AurumPositionDefinitiveReject(result);
   AurumAuditPosition(account,opening_signal,position,intent,partial ? "POSITION_PARTIAL_RESPONSE" : "POSITION_STOP_RESPONSE",
                      rejected ? "REJECTED" : "PENDING",result.retcode);
#else
   (void)opening_signal;
#endif
   if(AurumPositionDefinitiveReject(result))
     {
      intent.action=partial ? POSITION_PARTIAL_SETTLED : POSITION_STOP_SETTLED;
      entry_safe=AurumAppendPositionIntent(lock,intent);
      return entry_safe ? "POSITION_BROKER_REJECTED" : "POSITION_STATE_UNAVAILABLE";
     }
   return partial ? "POSITION_PARTIAL_PENDING" : "POSITION_STOP_PENDING";
  }

string AurumManagePosition(const int lock,const int journal,const long header,const string account,const string symbol,
                           const long magic,const int deviation,const AurumPositionSettings &settings,
                           const AurumPositionTrail &trail,const ulong ticket,const bool allow_send,bool &entry_safe)
  {
   entry_safe=false;
   if(!AurumValidPositionSettings(settings) || deviation<0)
      return "POSITION_SETTINGS_INVALID";
   AurumManagedPosition position;
   if(!AurumReadManagedPosition(ticket,symbol,magic,position))
      return "POSITION_OWNERSHIP_UNKNOWN";
   if(!AurumPositiveNumber(position.stop) || !AurumPositiveNumber(position.target))
      return "EXECUTION_PROTECTION_MISSING";
   AurumPositionBasis basis;
   if(!AurumReadPositionBasis(symbol,magic,position,basis))
      return "POSITION_BASIS_UNAVAILABLE";
   AurumExecutionRecord key,latest,opening;
   ZeroMemory(key);
   key.symbol=AurumSignalHash(symbol);
   bool seen;
   if(!AurumReadExecutions(journal,header,key,latest,opening,seen,basis.order))
      return "POSITION_STATE_UNAVAILABLE";
   long linked_order=0;
   if(opening.deal==0 || opening.magic!=magic ||
      opening.side!=(position.type==POSITION_TYPE_BUY ? ORDER_TYPE_BUY : ORDER_TYPE_SELL) ||
      !HistoryDealGetInteger(opening.deal,DEAL_ORDER,linked_order) || linked_order!=(long)basis.order)
      return "POSITION_OWNERSHIP_UNKNOWN";
   AurumPositionActions actions;
   if(!AurumReadPositionActions(lock,header,position.identifier,basis.order,actions) ||
      AurumExecutionAccount()!=account)
      return "POSITION_STATE_UNAVAILABLE";
   if(actions.stop.action==POSITION_STOP_PENDING)
     {
      const double tolerance=4*DBL_EPSILON*MathAbs(actions.stop.value);
      if(MathAbs(position.stop-actions.stop.value)>tolerance || position.target!=actions.stop.target)
         return "POSITION_STOP_PENDING";
      actions.stop.action=POSITION_STOP_SETTLED;
      if(!AurumAppendPositionIntent(lock,actions.stop))
         return "POSITION_STATE_UNAVAILABLE";
      PrintFormat("POSITION_STOP_CONFIRMED | ticket=%I64u | sl=%.8f",ticket,position.stop);
#ifdef __MQL5__
      AurumAuditPosition(account,opening.signal,position,actions.stop,"POSITION_STOP_CONFIRMED","CONFIRMED");
#endif
      entry_safe=true;
      return "POSITION_STOP_CONFIRMED";
     }
   if(actions.partial.action==POSITION_PARTIAL_PENDING)
     {
      if(basis.partial_order==0 || basis.partial_first_msc<actions.partial.quote_msc ||
         MathAbs(basis.partial_volume-actions.partial.value)>actions.partial.value*1e-8 ||
         position.target!=actions.partial.target)
         return "POSITION_PARTIAL_PENDING";
      actions.partial.action=POSITION_PARTIAL_SETTLED;
      if(!AurumAppendPositionIntent(lock,actions.partial))
         return "POSITION_STATE_UNAVAILABLE";
      PrintFormat("POSITION_PARTIAL_CONFIRMED | ticket=%I64u | order=%I64u | reduced=%.8f | remaining=%.8f",
                  ticket,basis.partial_order,basis.partial_volume,position.volume);
#ifdef __MQL5__
      AurumAuditPosition(account,opening.signal,position,actions.partial,"POSITION_PARTIAL_CONFIRMED","CONFIRMED");
#endif
      entry_safe=true;
      return "POSITION_PARTIAL_CONFIRMED";
     }
   entry_safe=true;
   if(!allow_send || !AurumDemoTradingAllowed())
      return "";
   MqlTick quote;
   AurumPlanBroker broker;
   if(!SymbolInfoTick(symbol,quote) || !AurumPositionQuote(quote,TimeTradeServer(),settings.quote_age) ||
      !AurumPositionBroker(symbol,broker))
      return "POSITION_MARKET_DATA_UNAVAILABLE";
   if(!AurumPositionOutsideFreeze(position,broker,quote))
      return "POSITION_FROZEN";
   const double progress=AurumPositionProgress(position,basis,quote);
   if(!MathIsValidNumber(progress))
      return "POSITION_BASIS_UNAVAILABLE";
   const double stop=AurumManagedStop(position,basis.entry_price,settings,broker,quote,trail,progress);
   MqlTradeRequest request;
   ZeroMemory(request);
   AurumPositionIntent intent;
   ZeroMemory(intent);
   intent.position_id=position.identifier;
   intent.entry_order=basis.order;
   intent.quote_msc=quote.time_msc;
   intent.target=position.target;
   if(stop>0)
     {
      if(quote.time_msc-actions.stop.quote_msc<1000)
         return "POSITION_WAIT_FRESH_QUOTE";
      intent.action=POSITION_STOP_PENDING;
      intent.value=stop;
      request.action=TRADE_ACTION_SLTP;
      request.symbol=symbol;
      request.magic=(ulong)magic;
      request.position=ticket;
      request.sl=stop;
      request.tp=position.target;
     }
   else if(settings.partial_enabled && progress>=settings.partial_r && actions.partial.action==POSITION_ACTION_NONE &&
           basis.reduced==0)
     {
      // Partial reduction is only eligible after broker-side break-even protection.
      const int side=position.type==POSITION_TYPE_BUY ? 1 : -1;
      const double breakeven=AurumBreakeven(side,basis.entry_price,settings,broker);
      if(!AurumPositiveNumber(breakeven) || !AurumStopObserved(position,breakeven))
         return "POSITION_PARTIAL_WAIT_PROTECTION";
      if(!AurumPartialRequest(symbol,magic,deviation,quote,position,settings.partial_fraction,request))
         return "POSITION_PARTIAL_UNSUPPORTED_OR_VOLUME";
      intent.action=POSITION_PARTIAL_PENDING;
      intent.value=request.volume;
     }
   else
      return "";
   return AurumDispatchPositionAction(lock,account,magic,opening.signal,position,quote,settings.quote_age,
                                      request,intent,entry_safe);
  }

#endif
