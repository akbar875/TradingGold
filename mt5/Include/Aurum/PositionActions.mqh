#ifndef AURUM_POSITION_ACTIONS_MQH
#define AURUM_POSITION_ACTIONS_MQH

enum AurumPositionAction
  {
   POSITION_ACTION_NONE,
   POSITION_STOP_PENDING,
   POSITION_STOP_SETTLED,
   POSITION_PARTIAL_PENDING,
   POSITION_PARTIAL_SETTLED
  };

struct AurumPositionIntent
  {
   ulong position_id;
   ulong entry_order;
   long quote_msc;
   double value;
   double target;
   AurumPositionAction action;
   ulong seal;
  };

struct AurumPositionActions
  {
   AurumPositionIntent stop;
   AurumPositionIntent partial;
  };

ulong AurumPositionSeal(const AurumPositionIntent &intent)
  {
   const ulong prime=(ulong)0x100000001B3;
   ulong seal=(intent.position_id^intent.entry_order)*prime;
   seal=(seal^(ulong)intent.quote_msc)*prime;
   seal=(seal^AurumSignalHash(DoubleToString(intent.value,16)))*prime;
   seal=(seal^AurumSignalHash(DoubleToString(intent.target,16)))*prime;
   return (seal^(ulong)intent.action)*prime;
  }

bool AurumValidPositionIntent(const AurumPositionIntent &intent)
  {
   return intent.position_id!=0 && intent.entry_order!=0 && intent.quote_msc>0 &&
          AurumPositiveNumber(intent.value) &&
          AurumPositiveNumber(intent.target) &&
          intent.action>=POSITION_STOP_PENDING && intent.action<=POSITION_PARTIAL_SETTLED &&
          intent.seal==AurumPositionSeal(intent);
  }

bool AurumApplyPositionIntent(const AurumPositionIntent &intent,AurumPositionIntent &previous)
  {
   if(intent.action==POSITION_STOP_SETTLED || intent.action==POSITION_PARTIAL_SETTLED)
     {
      if((int)intent.action!=(int)previous.action+1 || intent.quote_msc!=previous.quote_msc ||
         intent.value!=previous.value || intent.target!=previous.target)
         return false;
     }
   else if(previous.action!=POSITION_ACTION_NONE &&
           (previous.action!=POSITION_STOP_SETTLED || intent.action!=POSITION_STOP_PENDING ||
            intent.quote_msc<=previous.quote_msc))
      return false;
   previous=intent;
   return true;
  }

// The AU-014 lock already persists an account-bound header. Its append-only tail
// keeps reservations under the same exclusive handle as entry and reconciliation.
bool AurumReadPositionActions(const int lock,const long header,const ulong position_id,
                              const ulong entry_order,AurumPositionActions &actions)
  {
   ZeroMemory(actions);
   ResetLastError();
   const ulong size=FileSize(lock);
   const ulong record_size=sizeof(AurumPositionIntent);
   if(GetLastError()!=0 || size<sizeof(long) || (size-sizeof(long))%record_size!=0 ||
      !FileSeek(lock,0,SEEK_SET) || FileReadLong(lock)!=header || GetLastError()!=0)
      return false;
   for(ulong offset=sizeof(long);offset<size;offset+=record_size)
     {
      AurumPositionIntent intent;
      if(FileReadStruct(lock,intent)!=record_size || GetLastError()!=0 || !AurumValidPositionIntent(intent))
         return false;
      if(intent.position_id!=position_id)
         continue;
      if(entry_order!=0 && intent.entry_order!=entry_order)
         return false;
      if(intent.action==POSITION_STOP_PENDING || intent.action==POSITION_STOP_SETTLED)
        {
         if(!AurumApplyPositionIntent(intent,actions.stop))
            return false;
        }
      else if(!AurumApplyPositionIntent(intent,actions.partial))
         return false;
     }
   return true;
  }

bool AurumAppendPositionIntent(const int lock,AurumPositionIntent &intent)
  {
   intent.seal=AurumPositionSeal(intent);
   ResetLastError();
   if(!AurumValidPositionIntent(intent) || !FileSeek(lock,0,SEEK_END) ||
      FileWriteStruct(lock,intent)!=sizeof(AurumPositionIntent) || GetLastError()!=0)
      return false;
   FileFlush(lock);
   return GetLastError()==0;
  }

#endif
