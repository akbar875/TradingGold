#ifndef AURUM_DEMO_EXECUTION_MQH
#define AURUM_DEMO_EXECUTION_MQH

#include <Trade/Trade.mqh>
#include <Aurum/ExecutionState.mqh>
#include <Aurum/PositionSizing.mqh>
#include <Aurum/Signals.mqh>
#include <Aurum/PositionActions.mqh>

string AurumExecutionSettingsBlock(const bool signal_only,const bool auto_trade,const bool demo_only,
                                   const string live_confirmation,const int deviation,const bool provision)
  {
   if(!demo_only || live_confirmation!="")
      return "EXECUTION_LIVE_DISABLED";
   if(signal_only==auto_trade || deviation<0 || (provision && !signal_only))
      return "EXECUTION_SETTINGS_INVALID";
   return "";
  }

bool AurumDemoAccount()
  {
   ResetLastError();
   const bool demo=!MQLInfoInteger(MQL_TESTER) && TerminalInfoInteger(TERMINAL_CONNECTED) &&
                   AccountInfoInteger(ACCOUNT_TRADE_MODE)==ACCOUNT_TRADE_MODE_DEMO;
   return demo && GetLastError()==0;
  }

bool AurumDemoTradingAllowed()
  {
   return AurumDemoAccount() && TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) &&
          MQLInfoInteger(MQL_TRADE_ALLOWED) && AccountInfoInteger(ACCOUNT_TRADE_ALLOWED) &&
          AccountInfoInteger(ACCOUNT_TRADE_EXPERT);
  }

string AurumExecutionPanelStatus(const bool signal_only,const bool kill_switch)
  {
   string account="UNKNOWN";
   if(MQLInfoInteger(MQL_TESTER))
      account="TESTER";
   else if(!TerminalInfoInteger(TERMINAL_CONNECTED))
      account="OFFLINE";
   else
     {
      ResetLastError();
      const long mode=AccountInfoInteger(ACCOUNT_TRADE_MODE);
      if(GetLastError()==0)
        {
         if(mode==ACCOUNT_TRADE_MODE_DEMO)
            account="DEMO";
         else if(mode==ACCOUNT_TRADE_MODE_REAL)
            account="REAL";
         else if(mode==ACCOUNT_TRADE_MODE_CONTEST)
            account="CONTEST";
        }
     }
   string status="BLOCKED | EXECUTION_DEMO_REQUIRED";
   if(kill_switch)
      status="BLOCKED | KILL_SWITCH";
   else if(signal_only)
      status="OFF | SIGNAL ONLY";
   else if(account=="DEMO")
      status=AurumDemoTradingAllowed() ? "DEMO AUTO | ENTRY GATES APPLY" : "BLOCKED | EXECUTION_TRADE_DISABLED";
   return "ACCOUNT: "+account+" | LIVE: DISABLED | ORDERS: "+status;
  }

string AurumExecutionAccount()
  {
   return AurumSignalScope(AccountInfoInteger(ACCOUNT_LOGIN),AccountInfoString(ACCOUNT_SERVER),"DEMO_EXECUTION");
  }

string AurumExecutionExposure(const string symbol,const long magic,const bool clean_start)
  {
   const long mode=AccountInfoInteger(ACCOUNT_MARGIN_MODE);
   if(mode!=ACCOUNT_MARGIN_MODE_RETAIL_HEDGING && mode!=ACCOUNT_MARGIN_MODE_RETAIL_NETTING &&
      mode!=ACCOUNT_MARGIN_MODE_EXCHANGE)
      return "EXECUTION_EXPOSURE_UNKNOWN";
   const bool hedging=mode==ACCOUNT_MARGIN_MODE_RETAIL_HEDGING;
   const int order_count=OrdersTotal();
   const int position_count=PositionsTotal();
   ResetLastError();
   for(int index=0;index<position_count;++index)
     {
      if(PositionGetTicket(index)==0)
         return "EXECUTION_EXPOSURE_UNKNOWN";
      if(PositionGetInteger(POSITION_MAGIC)==magic)
        {
         if(clean_start)
            return "EXECUTION_STATE_MISSING";
         if(!AurumPositiveNumber(PositionGetDouble(POSITION_SL)) ||
            !AurumPositiveNumber(PositionGetDouble(POSITION_TP)))
            return "EXECUTION_PROTECTION_MISSING";
        }
      else if(!hedging && PositionGetString(POSITION_SYMBOL)==symbol)
         return "EXECUTION_FOREIGN_NETTING_POSITION";
     }
   for(int index=0;index<order_count;++index)
     {
      if(OrderGetTicket(index)==0)
         return "EXECUTION_EXPOSURE_UNKNOWN";
      if(OrderGetInteger(ORDER_MAGIC)==magic || (!hedging && OrderGetString(ORDER_SYMBOL)==symbol))
         return "EXECUTION_ACTIVE_ORDER";
     }
   return GetLastError()!=0 || order_count!=OrdersTotal() || position_count!=PositionsTotal()
          ? "EXECUTION_EXPOSURE_UNKNOWN" : "";
  }

bool AurumExecutionCleanHistory(const long magic,const datetime now)
  {
   if(now<=0 || !HistorySelect(0,now))
      return false;
   ResetLastError();
   for(int index=0;index<HistoryOrdersTotal();++index)
     {
      const ulong ticket=HistoryOrderGetTicket(index);
      if(ticket==0 || HistoryOrderGetInteger(ticket,ORDER_MAGIC)==magic)
         return false;
     }
   for(int index=0;index<HistoryDealsTotal();++index)
     {
      const ulong ticket=HistoryDealGetTicket(index);
      if(ticket==0 || HistoryDealGetInteger(ticket,DEAL_MAGIC)==magic)
         return false;
     }
   return GetLastError()==0;
  }

bool AurumExecutionRiskSeesFill(const ulong deal)
  {
   for(int index=0;index<HistoryDealsTotal();++index)
      if(HistoryDealGetTicket(index)==deal)
         return true;
   return false;
  }

bool AurumWriteExecutionHeader(const int handle,const long header)
  {
   ResetLastError();
   if(FileWriteLong(handle,header)!=sizeof(long) || GetLastError()!=0)
      return false;
   FileFlush(handle);
   return GetLastError()==0;
  }

int AurumOpenExecutionJournal(const int lock,const string path,const long header,const string account,
                              const string symbol,const long magic,const datetime now,const bool provision)
  {
   ResetLastError();
   const ulong size=FileSize(lock);
   if(GetLastError()!=0)
      return INVALID_HANDLE;
   if(size!=0)
     {
      AurumPositionActions actions;
      if(!AurumReadPositionActions(lock,header,0,0,actions) || !FileIsExist(path,FILE_COMMON))
         return INVALID_HANDLE;
      return FileOpen(path,FILE_READ|FILE_WRITE|FILE_BIN|FILE_COMMON);
     }
   if(!provision || FileIsExist(path,FILE_COMMON) || AurumExecutionExposure(symbol,magic,true)!="" ||
      !AurumExecutionCleanHistory(magic,now) || AurumExecutionAccount()!=account || !AurumDemoAccount())
      return INVALID_HANDLE;
   const int journal=FileOpen(path,FILE_READ|FILE_WRITE|FILE_BIN|FILE_COMMON);
   if(journal==INVALID_HANDLE)
      return INVALID_HANDLE;
   if(!AurumWriteExecutionHeader(journal,header) || !AurumWriteExecutionHeader(lock,header) ||
      !FileSeek(journal,0,SEEK_SET))
     {
      FileClose(journal);
      return INVALID_HANDLE;
     }
   return journal;
  }

// HistorySelect belongs to this observation. A zero ticket means no matching broker evidence yet.
bool AurumFindExecutionOrder(const AurumExecutionRecord &record,const datetime now,ulong &order)
  {
   order=0;
   const datetime sent=(datetime)(record.quote_msc/1000);
   if(now<sent || !HistorySelect(sent,now))
      return false;
   ulong expected=record.order;
   if(record.deal!=0)
     {
      long deal_order=0;
      if(!HistoryDealGetInteger(record.deal,DEAL_ORDER,deal_order) || deal_order<=0 ||
         (expected!=0 && expected!=(ulong)deal_order))
         return false;
      expected=(ulong)deal_order;
     }
   const string comment=AurumExecutionSignalId(record.signal);
   ResetLastError();
   for(int index=0;index<HistoryOrdersTotal();++index)
     {
      const ulong ticket=HistoryOrderGetTicket(index);
      if(ticket==0)
         return false;
      const bool identity=HistoryOrderGetString(ticket,ORDER_COMMENT)==comment;
      if(ticket!=expected && !identity)
         continue;
      if(order!=0 || (expected!=0 && ticket!=expected) ||
         HistoryOrderGetInteger(ticket,ORDER_MAGIC)!=record.magic ||
         HistoryOrderGetInteger(ticket,ORDER_TYPE)!=record.side ||
         AurumSignalHash(HistoryOrderGetString(ticket,ORDER_SYMBOL))!=record.symbol ||
         HistoryOrderGetInteger(ticket,ORDER_TIME_SETUP)<sent)
         return false;
      order=ticket;
     }
   return GetLastError()==0;
  }

string AurumExecutionPositionProof(const long position,const AurumExecutionRecord &record,
                                   const double filled,const double closed)
  {
   const int count=PositionsTotal();
   ResetLastError();
   for(int index=0;index<count;++index)
     {
      if(PositionGetTicket(index)==0)
         return "EXECUTION_RECONCILE_PENDING";
      if(PositionGetInteger(POSITION_IDENTIFIER)!=position)
         continue;
      if(PositionGetInteger(POSITION_MAGIC)!=record.magic ||
         AurumSignalHash(PositionGetString(POSITION_SYMBOL))!=record.symbol)
         return "EXECUTION_OWNERSHIP_UNKNOWN";
      if(!AurumPositiveNumber(PositionGetDouble(POSITION_SL)) ||
         !AurumPositiveNumber(PositionGetDouble(POSITION_TP)))
         return "EXECUTION_PROTECTION_MISSING";
      return GetLastError()==0 ? "" : "EXECUTION_RECONCILE_PENDING";
     }
   const double tolerance=filled*1e-8;
   return GetLastError()==0 && PositionsTotal()==count && MathAbs(closed-filled)<=tolerance
          ? "" : "EXECUTION_RECONCILE_PENDING";
  }

string AurumReconcileExecution(AurumExecutionRecord &record,const datetime now)
  {
   ulong order=0;
   if(!AurumFindExecutionOrder(record,now,order) || order==0)
      return "EXECUTION_RECONCILE_PENDING";
   ResetLastError();
   const long state=HistoryOrderGetInteger(order,ORDER_STATE);
   const long position=HistoryOrderGetInteger(order,ORDER_POSITION_ID);
   const double initial=HistoryOrderGetDouble(order,ORDER_VOLUME_INITIAL);
   const double remaining=HistoryOrderGetDouble(order,ORDER_VOLUME_CURRENT);
   if(GetLastError()!=0 || (state!=ORDER_STATE_FILLED && state!=ORDER_STATE_CANCELED &&
       state!=ORDER_STATE_REJECTED && state!=ORDER_STATE_EXPIRED) ||
      !AurumPositiveNumber(initial) || !MathIsValidNumber(remaining) || remaining<0 || remaining>initial)
      return "EXECUTION_RECONCILE_PENDING";

   const long side=record.side==ORDER_TYPE_BUY ? DEAL_TYPE_BUY : DEAL_TYPE_SELL;
   ulong first_deal=0;
   bool expected_deal_found=record.deal==0;
   double filled=0;
   double closed=0;
   for(int index=0;index<HistoryDealsTotal();++index)
     {
      const ulong deal=HistoryDealGetTicket(index);
      if(deal==0)
         return "EXECUTION_RECONCILE_PENDING";
      const long entry=HistoryDealGetInteger(deal,DEAL_ENTRY);
      const long deal_position=HistoryDealGetInteger(deal,DEAL_POSITION_ID);
      const long deal_order=HistoryDealGetInteger(deal,DEAL_ORDER);
      if((ulong)deal_order==order)
        {
         if(entry!=DEAL_ENTRY_IN || position<=0 || deal_position!=position ||
            HistoryDealGetInteger(deal,DEAL_MAGIC)!=record.magic ||
            HistoryDealGetInteger(deal,DEAL_TYPE)!=side ||
            AurumSignalHash(HistoryDealGetString(deal,DEAL_SYMBOL))!=record.symbol)
            return "EXECUTION_OWNERSHIP_UNKNOWN";
         const double volume=HistoryDealGetDouble(deal,DEAL_VOLUME);
         if(!AurumPositiveNumber(volume))
            return "EXECUTION_RECONCILE_PENDING";
         filled+=volume;
         if(first_deal==0)
            first_deal=deal;
         if(deal==record.deal)
            expected_deal_found=true;
        }
      else if(position>0 && deal_position==position && (entry==DEAL_ENTRY_OUT || entry==DEAL_ENTRY_OUT_BY))
        {
         const double volume=HistoryDealGetDouble(deal,DEAL_VOLUME);
         if(!AurumPositiveNumber(volume))
            return "EXECUTION_RECONCILE_PENDING";
         closed+=volume;
        }
     }
   const double expected=state==ORDER_STATE_FILLED ? initial : initial-remaining;
   if(GetLastError()!=0 || !MathIsValidNumber(filled) || !MathIsValidNumber(closed) ||
      !expected_deal_found || MathAbs(filled-expected)>initial*1e-8 ||
      (filled==0 && (state==ORDER_STATE_FILLED || position!=0)))
      return "EXECUTION_RECONCILE_PENDING";
   if(filled>0)
     {
      if(!AurumPositiveNumber(HistoryOrderGetDouble(order,ORDER_SL)) ||
         !AurumPositiveNumber(HistoryOrderGetDouble(order,ORDER_TP)))
         return "EXECUTION_PROTECTION_MISSING";
      const string protection=AurumExecutionPositionProof(position,record,filled,closed);
      if(protection!="")
         return protection;
     }
   record.order=order;
   if(record.deal==0)
      record.deal=first_deal;
   record.phase=EXEC_SETTLED;
   return "";
  }

bool AurumDemoRequest(const string symbol,const long side,const long magic,const int deviation,
                      const MqlTick &quote,const AurumTradePlan &plan,const AurumPositionSize &size,
                      const string signal_id,MqlTradeRequest &request)
  {
   long execution,fill,order_modes,trade_mode;
   double point;
   if(!SymbolInfoInteger(symbol,SYMBOL_TRADE_EXEMODE,execution) ||
      !SymbolInfoInteger(symbol,SYMBOL_FILLING_MODE,fill) ||
      !SymbolInfoInteger(symbol,SYMBOL_ORDER_MODE,order_modes) ||
      !SymbolInfoInteger(symbol,SYMBOL_TRADE_MODE,trade_mode) ||
      !SymbolInfoDouble(symbol,SYMBOL_POINT,point) || !AurumPositiveNumber(point))
      return false;
   const bool buy=side==ORDER_TYPE_BUY;
   const long capabilities=SYMBOL_ORDER_MARKET|SYMBOL_ORDER_SL|SYMBOL_ORDER_TP;
   if((order_modes&capabilities)!=capabilities ||
      (trade_mode!=SYMBOL_TRADE_MODE_FULL && trade_mode!=(buy ? SYMBOL_TRADE_MODE_LONGONLY : SYMBOL_TRADE_MODE_SHORTONLY)))
      return false;
   const bool quoted=execution==SYMBOL_TRADE_EXECUTION_REQUEST || execution==SYMBOL_TRADE_EXECUTION_INSTANT;
   if(!quoted && execution!=SYMBOL_TRADE_EXECUTION_MARKET && execution!=SYMBOL_TRADE_EXECUTION_EXCHANGE)
      return false;
   ENUM_ORDER_TYPE_FILLING filling=ORDER_FILLING_FOK;
   if(!quoted && (fill&SYMBOL_FILLING_FOK)==0)
     {
      if((fill&SYMBOL_FILLING_IOC)==0)
         return false;
      filling=ORDER_FILLING_IOC;
     }
   const double entry=buy ? quote.ask : quote.bid;
   const double adverse=buy ? entry+deviation*point : entry-deviation*point;
   if((side!=ORDER_TYPE_BUY && side!=ORDER_TYPE_SELL) || magic<=0 || deviation<0 || signal_id=="" ||
      quote.time_msc<=0 || quote.time_msc/1000!=quote.time ||
      !AurumPositiveNumber(size.volume) || entry!=plan.entry || !AurumPositiveNumber(adverse) ||
      !AurumPositiveNumber(plan.stop_loss) || !AurumPositiveNumber(plan.take_profit) ||
      (buy ? plan.stop_loss>=entry || plan.take_profit<=adverse || adverse>plan.zone_high :
             plan.stop_loss<=entry || plan.take_profit>=adverse || adverse<plan.zone_low))
      return false;
   ZeroMemory(request);
   request.action=TRADE_ACTION_DEAL;
   request.symbol=symbol;
   request.magic=(ulong)magic;
   request.type=(ENUM_ORDER_TYPE)side;
   request.volume=size.volume;
   request.price=entry;
   request.sl=plan.stop_loss;
   request.tp=plan.take_profit;
   request.deviation=(ulong)deviation;
   request.type_filling=filling;
   request.comment=signal_id;
   return true;
  }

bool AurumExecutionBudgetStillValid(const MqlTradeRequest &request,const AurumTradePlan &plan,
                                    const AurumPositionSize &size,const AurumSizingSettings &settings)
  {
   const double equity=AccountInfoDouble(ACCOUNT_EQUITY);
   const double free_margin=AccountInfoDouble(ACCOUNT_MARGIN_FREE);
   double lower_margin=0,upper_margin=0;
   return AurumPositiveNumber(equity) && AurumPositiveNumber(free_margin) &&
          (!settings.require_leverage_2000 || AccountInfoInteger(ACCOUNT_LEVERAGE)==2000) &&
          size.estimated_loss<=equity*(settings.risk_percent/100.0) &&
          OrderCalcMargin(request.type,request.symbol,request.volume,plan.zone_low,lower_margin) &&
          OrderCalcMargin(request.type,request.symbol,request.volume,plan.zone_high,upper_margin) &&
          AurumPositiveNumber(lower_margin) && AurumPositiveNumber(upper_margin) &&
          MathMax(lower_margin,upper_margin)<=free_margin*(settings.max_margin_percent/100.0);
  }

bool AurumSubmitDemoRequest(const string account,const MqlTradeRequest &request,MqlTradeResult &result)
  {
   const bool buy=request.type==ORDER_TYPE_BUY;
   if(!AurumDemoTradingAllowed() || account=="" || AurumExecutionAccount()!=account ||
      request.action!=TRADE_ACTION_DEAL || request.symbol=="" || request.magic==0 ||
      (!buy && request.type!=ORDER_TYPE_SELL) ||
      (request.type_filling!=ORDER_FILLING_FOK && request.type_filling!=ORDER_FILLING_IOC) ||
      StringLen(request.comment)!=21 || StringSubstr(request.comment,0,5)!="AUR1-" ||
      !AurumPositiveNumber(request.volume) || !AurumPositiveNumber(request.price) ||
      !AurumPositiveNumber(request.sl) || !AurumPositiveNumber(request.tp) ||
      (buy ? request.sl>=request.price || request.tp<=request.price :
             request.sl<=request.price || request.tp>=request.price))
      return false;
   CTrade trade;
   trade.SetAsyncMode(false);
   trade.SetExpertMagicNumber(request.magic);
   trade.SetTypeFilling(request.type_filling);
   trade.SetDeviationInPoints(request.deviation);
   ResetLastError();
   const bool submitted=trade.PositionOpen(request.symbol,request.type,request.volume,request.price,
                                           request.sl,request.tp,request.comment);
   const int error=GetLastError();
   trade.Result(result);
   PrintFormat("DEMO_EXECUTION_RESPONSE | signal=%s | magic=%I64u | call=%d | error=%d | retcode=%u | external=%d | order=%I64u | deal=%I64u | requested=%.8f | confirmed=%.8f | price=%.8f | request_price=%.8f | side=%s | deviation_points=%I64u",
               request.comment,request.magic,(int)submitted,error,result.retcode,result.retcode_external,
               result.order,result.deal,request.volume,result.volume,result.price,request.price,
               buy ? "BUY" : "SELL",request.deviation);
   return true;
  }

#endif
