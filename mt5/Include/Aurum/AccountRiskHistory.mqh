#ifndef AURUM_ACCOUNT_RISK_HISTORY_MQH
#define AURUM_ACCOUNT_RISK_HISTORY_MQH

#include <Aurum/AccountRisk.mqh>

struct AurumRiskHistory
  {
   int deals_today;
   int entries_today;
   int open_total;
   int open_on_symbol;
   int losses;
   datetime cooldown_trigger;
   bool cash_flow;
   bool ownership_ambiguous;
   bool hedging;
  };

struct AurumRiskFill
  {
   ulong ticket;
   ulong position_id;
   long time_msc;
   bool opening;
   bool closing;
   bool owned;
   int side;
   int slot;
   double volume;
   double net;
  };

bool AurumReadRiskFill(const ulong ticket,const long type,const long time_msc,const long magic,
                      AurumRiskFill &fill,ulong &order)
  {
   long entry,owner,position_id;
   if(!HistoryDealGetInteger(ticket,DEAL_ENTRY,entry) ||
      !HistoryDealGetInteger(ticket,DEAL_MAGIC,owner) ||
      !HistoryDealGetInteger(ticket,DEAL_POSITION_ID,position_id) || position_id<=0)
      return false;
   double profit,commission,swap,fee;
   if(!HistoryDealGetDouble(ticket,DEAL_VOLUME,fill.volume) || !AurumPositiveNumber(fill.volume) ||
      !HistoryDealGetDouble(ticket,DEAL_PROFIT,profit) || !AurumRiskNumber(profit) ||
      !HistoryDealGetDouble(ticket,DEAL_COMMISSION,commission) || !AurumRiskNumber(commission) ||
      !HistoryDealGetDouble(ticket,DEAL_SWAP,swap) || !AurumRiskNumber(swap) ||
      !HistoryDealGetDouble(ticket,DEAL_FEE,fee) || !AurumRiskNumber(fee))
      return false;

   fill.ticket=ticket;
   fill.position_id=(ulong)position_id;
   fill.time_msc=time_msc;
   fill.net=profit+commission+swap+fee;
   fill.side=type==DEAL_TYPE_BUY ? 1 : -1;
   fill.owned=owner==magic;
   const bool canceled=type==DEAL_TYPE_BUY_CANCELED || type==DEAL_TYPE_SELL_CANCELED;
   fill.opening=!canceled && entry==DEAL_ENTRY_IN;
   fill.closing=!canceled && (entry==DEAL_ENTRY_OUT || entry==DEAL_ENTRY_OUT_BY);
   order=0;
   if(fill.owned && !canceled && (fill.opening || entry==DEAL_ENTRY_INOUT))
     {
      long order_id;
      if(!HistoryDealGetInteger(ticket,DEAL_ORDER,order_id) || order_id<=0)
         return false;
      order=(ulong)order_id;
     }
   return AurumRiskNumber(fill.net);
  }

bool AurumReadRiskHistory(const string symbol,const AurumRiskSettings &settings,const datetime day,const datetime now,
                          AurumRiskHistory &result)
  {
   ZeroMemory(result);
   ResetLastError();
   const long mode=AccountInfoInteger(ACCOUNT_MARGIN_MODE);
   if(GetLastError()!=0 || (mode!=ACCOUNT_MARGIN_MODE_RETAIL_HEDGING &&
      mode!=ACCOUNT_MARGIN_MODE_RETAIL_NETTING && mode!=ACCOUNT_MARGIN_MODE_EXCHANGE))
      return false;
   result.hedging=mode==ACCOUNT_MARGIN_MODE_RETAIL_HEDGING;
   if(!HistorySelect(0,now))
      return false;

   AurumRiskFill fills[];
   ulong ids[];
   ulong orders[];
   int used=0,order_count=0;
   const int deal_total=HistoryDealsTotal();
   long previous_msc=0;
   ulong previous_ticket=0;
   for(int index=0;index<deal_total;++index)
     {
      const ulong ticket=HistoryDealGetTicket(index);
      long type,time_msc;
      if(ticket==0 || !HistoryDealGetInteger(ticket,DEAL_TYPE,type) ||
         !HistoryDealGetInteger(ticket,DEAL_TIME_MSC,time_msc) || time_msc<=0 ||
         time_msc/1000>now || time_msc<previous_msc ||
         (time_msc==previous_msc && ticket<=previous_ticket))
         return false;
      previous_msc=time_msc;
      previous_ticket=ticket;
      const bool today=time_msc/1000>=day;
      if(today)
         ++result.deals_today;
      if(type!=DEAL_TYPE_BUY && type!=DEAL_TYPE_SELL &&
         type!=DEAL_TYPE_BUY_CANCELED && type!=DEAL_TYPE_SELL_CANCELED)
        {
         // Unallocated cash adjustments can mask an equity loss.
         if(today)
            result.cash_flow=true;
         continue;
        }
      if(ArrayResize(fills,used+1,256)!=used+1 || ArrayResize(ids,used+1,256)!=used+1)
         return false;
      ulong order;
      if(!AurumReadRiskFill(ticket,type,time_msc,settings.magic,fills[used],order))
         return false;
      ids[used]=fills[used].position_id;
      ++used;
      if(today && order!=0)
        {
         if(ArrayResize(orders,order_count+1,32)!=order_count+1)
            return false;
         orders[order_count++]=order;
        }
     }
   if((order_count>0 && !ArraySort(orders)) || (used>0 && !ArraySort(ids)))
      return false;
   for(int index=0;index<order_count;++index)
      if(index==0 || orders[index]!=orders[index-1])
         ++result.entries_today;

   // Compact IDs in place so partial fills share one accumulator.
   int unique=0;
   for(int index=0;index<used;++index)
      if(index==0 || ids[index]!=ids[unique-1])
         ids[unique++]=ids[index];
   AurumRiskPosition positions[];
   if(ArrayResize(ids,unique,0)!=unique || ArrayResize(positions,unique,0)!=unique)
      return false;
   for(int index=0;index<unique;++index)
      ZeroMemory(positions[index]);
   for(int index=0;index<used;++index)
     {
      const int slot=ArrayBsearch(ids,fills[index].position_id);
      if(slot<0 || slot>=unique || ids[slot]!=fills[index].position_id)
         return false;
      fills[index].slot=slot;
      const AurumRiskFill fill=fills[index];
      AurumApplyRiskFill(positions[slot],fill.opening,fill.closing,fill.owned,fill.side,
                         fill.volume,fill.net,fill.time_msc,fill.ticket);
      if(fill.closing && fill.owned && positions[slot].side==0)
         positions[slot].owned_opening=true; // An Aurum exit without its opening history is ambiguous.
     }

   result.open_total=PositionsTotal();
   for(int index=0;index<result.open_total;++index)
     {
      const ulong ticket=PositionGetTicket(index);
      string open_symbol;
      long position_id,owner,side;
      double volume;
      if(ticket==0 || !PositionSelectByTicket(ticket) ||
         !PositionGetString(POSITION_SYMBOL,open_symbol) || open_symbol=="" ||
         !PositionGetInteger(POSITION_IDENTIFIER,position_id) || position_id<=0 ||
         !PositionGetInteger(POSITION_MAGIC,owner) ||
         !PositionGetInteger(POSITION_TYPE,side) || (side!=POSITION_TYPE_BUY && side!=POSITION_TYPE_SELL) ||
         !PositionGetDouble(POSITION_VOLUME,volume) || !AurumPositiveNumber(volume))
         return false;
      const int slot=unique>0 ? ArrayBsearch(ids,(ulong)position_id) : -1;
      bool owned=owner==settings.magic;
      if(slot>=0 && slot<unique && ids[slot]==(ulong)position_id)
        {
         if(positions[slot].active)
            return false;
         positions[slot].active=true;
         owned=owned || positions[slot].owned_opening;
         if(owned && (!positions[slot].owned_opening || positions[slot].close_deal!=0 ||
            positions[slot].side!=(side==POSITION_TYPE_BUY ? 1 : -1) ||
            MathAbs(positions[slot].remaining-volume)>16.0*DBL_EPSILON*positions[slot].opened))
            return false;
        }
      else if(owned)
         return false;

      if(open_symbol==symbol)
        {
         if(owned)
            ++result.open_on_symbol;
         // Any netting position occupies the symbol. Another order would change that same position.
         if(!result.hedging && !owned)
            result.ownership_ambiguous=true;
        }
     }
   if(PositionsTotal()!=result.open_total || HistoryDealsTotal()!=deal_total)
      return false;

   for(int index=0;index<unique;++index)
     {
      const AurumRiskPosition position=positions[index];
      if(!position.owned_opening)
         continue;
      if(position.invalid || position.foreign_opening)
         result.ownership_ambiguous=true;
      else if(!position.active && (position.close_deal==0 || position.remaining!=0))
         return false;
     }
   for(int index=0;index<used;++index)
     {
      const AurumRiskPosition position=positions[fills[index].slot];
      if(position.close_deal!=fills[index].ticket || !position.owned_opening ||
         position.foreign_opening || position.invalid || position.active)
         continue;
      result.losses=position.net<0 ? result.losses+1 : 0;
      if(result.losses>=settings.max_losses)
         result.cooldown_trigger=(datetime)(position.close_msc/1000);
     }
   return true;
  }

#endif
