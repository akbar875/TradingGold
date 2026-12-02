#ifndef AURUM_EXECUTION_STATE_MQH
#define AURUM_EXECUTION_STATE_MQH

enum AurumExecutionPhase
  {
   EXEC_RESERVED=1,
   EXEC_AWAITING,
   EXEC_RETRY,
   EXEC_SETTLED
  };

struct AurumExecutionRecord
  {
   ulong signal;
   ulong symbol;
   datetime bar;
   long quote_msc;
   long magic;
   long side;
   ulong order;
   ulong deal;
   uint retcode;
   int attempt;
   AurumExecutionPhase phase;
   ulong seal;
  };

bool AurumExecutionPending(const AurumExecutionRecord &record)
  {
   return record.phase==EXEC_RESERVED || record.phase==EXEC_AWAITING;
  }

AurumExecutionPhase AurumExecutionResponse(const uint retcode,const ulong order,const ulong deal,
                                          const int attempt)
  {
   if(order!=0 || deal!=0)
      return EXEC_AWAITING;
   switch(retcode)
     {
      case TRADE_RETCODE_REQUOTE:
      case TRADE_RETCODE_PRICE_CHANGED:
         return attempt==1 ? EXEC_RETRY : EXEC_SETTLED;
      case TRADE_RETCODE_REJECT:
      case TRADE_RETCODE_INVALID:
      case TRADE_RETCODE_INVALID_VOLUME:
      case TRADE_RETCODE_INVALID_PRICE:
      case TRADE_RETCODE_INVALID_STOPS:
      case TRADE_RETCODE_INVALID_FILL:
      case TRADE_RETCODE_TRADE_DISABLED:
      case TRADE_RETCODE_MARKET_CLOSED:
      case TRADE_RETCODE_NO_MONEY:
         return EXEC_SETTLED;
     }
   return EXEC_AWAITING;
  }

ulong AurumExecutionSeal(const AurumExecutionRecord &record)
  {
   const ulong prime=(ulong)0x100000001B3;
   ulong seal=((ulong)0xCBF29CE484222325^record.signal)*prime;
   seal=(seal^record.symbol)*prime;
   seal=(seal^(ulong)record.bar)*prime;
   seal=(seal^(ulong)record.quote_msc)*prime;
   seal=(seal^(ulong)record.magic)*prime;
   seal=(seal^(ulong)record.side)*prime;
   seal=(seal^record.order)*prime;
   seal=(seal^record.deal)*prime;
   seal=(seal^record.retcode)*prime;
   seal=(seal^(ulong)record.attempt)*prime;
   return (seal^(ulong)record.phase)*prime;
  }

bool AurumValidExecutionRecord(const AurumExecutionRecord &record)
  {
   if(record.signal==0 || record.symbol==0 || record.bar<=0 || record.quote_msc/1000<=record.bar ||
      record.magic<=0 || (record.side!=ORDER_TYPE_BUY && record.side!=ORDER_TYPE_SELL) ||
      (record.attempt!=1 && record.attempt!=2) || record.seal!=AurumExecutionSeal(record))
      return false;
   switch(record.phase)
     {
      case EXEC_RESERVED:
         return record.order==0 && record.deal==0 && record.retcode==0;
      case EXEC_AWAITING:
         return true;
      case EXEC_SETTLED:
         return record.deal==0 || record.order!=0;
      case EXEC_RETRY:
         return record.attempt==1 &&
                AurumExecutionResponse(record.retcode,record.order,record.deal,record.attempt)==EXEC_RETRY;
     }
   return false;
  }

bool AurumSameExecution(const AurumExecutionRecord &left,const AurumExecutionRecord &right)
  {
   return left.signal==right.signal && left.symbol==right.symbol && left.bar==right.bar &&
          left.magic==right.magic && left.side==right.side;
  }

bool AurumExecutionTransition(const AurumExecutionRecord &previous,const AurumExecutionRecord &next)
  {
   if(AurumExecutionPending(previous))
      return AurumSameExecution(previous,next) && previous.attempt==next.attempt &&
             previous.quote_msc==next.quote_msc && next.phase!=EXEC_RESERVED &&
             (previous.phase==EXEC_RESERVED || next.phase==EXEC_SETTLED) &&
             (previous.phase==EXEC_RESERVED || previous.retcode==next.retcode) &&
             (previous.order==0 || previous.order==next.order) &&
             (previous.deal==0 || previous.deal==next.deal);
   if(next.phase!=EXEC_RESERVED)
      return false;
   if(next.attempt==1)
      return previous.signal!=next.signal;
   return previous.phase==EXEC_RETRY && AurumSameExecution(previous,next) &&
          next.quote_msc>previous.quote_msc;
  }

// The caller holds the account-wide exclusive handle for the entire read/check/send sequence.
bool AurumReadExecutions(const int handle,const long header,const AurumExecutionRecord &candidate,
                         AurumExecutionRecord &latest,AurumExecutionRecord &symbol_fill,bool &already_seen,
                         const ulong entry_order=0)
  {
   ZeroMemory(latest);
   ZeroMemory(symbol_fill);
   already_seen=false;
   ResetLastError();
   const ulong size=FileSize(handle);
   const ulong bytes=sizeof(AurumExecutionRecord);
   if(GetLastError()!=0 || size<sizeof(long) || (size-sizeof(long))%bytes!=0 || !FileSeek(handle,0,SEEK_SET) ||
      FileReadLong(handle)!=header || GetLastError()!=0)
      return false;
   for(ulong offset=sizeof(long);offset<size;offset+=bytes)
     {
      AurumExecutionRecord record;
      if(FileReadStruct(handle,record)!=bytes || GetLastError()!=0 ||
         !AurumValidExecutionRecord(record) || !AurumExecutionTransition(latest,record))
         return false;
      if(candidate.signal!=0 && (candidate.signal==record.signal ||
         (candidate.symbol==record.symbol && candidate.bar<=record.bar)))
         already_seen=true;
      if(candidate.symbol==record.symbol && record.phase==EXEC_SETTLED && record.deal!=0 &&
         (entry_order==0 || record.order==entry_order))
         symbol_fill=record;
      latest=record;
     }
   return true;
  }

bool AurumAppendExecution(const int handle,AurumExecutionRecord &record)
  {
   record.seal=AurumExecutionSeal(record);
   ResetLastError();
   if(!AurumValidExecutionRecord(record) || !FileSeek(handle,0,SEEK_END) ||
      FileWriteStruct(handle,record)!=sizeof(AurumExecutionRecord) || GetLastError()!=0)
      return false;
   FileFlush(handle);
   return GetLastError()==0;
  }

int AurumExecutionAttempt(const AurumExecutionRecord &latest,const AurumExecutionRecord &candidate,
                          const bool already_seen)
  {
   if(AurumExecutionPending(latest) || candidate.signal==0)
      return 0;
   if(!already_seen)
      return 1;
   if(latest.phase==EXEC_RETRY && AurumSameExecution(latest,candidate) &&
      candidate.quote_msc>latest.quote_msc)
      return 2;
   return 0;
  }

#endif
