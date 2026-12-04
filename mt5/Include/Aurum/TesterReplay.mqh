#ifndef AURUM_TESTER_REPLAY_MQH
#define AURUM_TESTER_REPLAY_MQH

#include <Aurum/SignalBridge.mqh>

#define AURUM_REPLAY_MAX_BYTES 8388608
#define AURUM_REPLAY_HEADER "decision_utc,ai_status,action,p_buy,p_sell,p_wait"

struct AurumReplayRow
  {
   long closed_utc;
   bool valid;
   AurumBridgeSignal prediction;
  };

class AurumTesterReplay
  {
private:
   AurumReplayRow rows[];
   string model;

   string Parse(const string payload,const string symbol,const int ttl)
     {
      if(StringLen(payload)==0 || StringGetCharacter(payload,StringLen(payload)-1)!=10)
         return "REPLAY_FORMAT";
      string lines[],fields[];
      const int count=StringSplit(StringSubstr(payload,0,StringLen(payload)-1),10,lines);
      if(count<3 || lines[1]!=AURUM_REPLAY_HEADER || StringSplit(lines[0],',',fields)!=5 ||
         fields[0]!="AURUM_OOS_1")
         return "REPLAY_FORMAT";
      if(fields[1]!=symbol || !AurumBridgeModelVersion(fields[2]) || fields[4]!=IntegerToString(ttl))
         return "REPLAY_CONTEXT_MISMATCH";
      long previous=0;
      if(!AurumBridgeEpoch(fields[3],previous) || previous<=0 || previous%AURUM_BRIDGE_BAR_SECONDS!=0)
         return "REPLAY_TIME_INVALID";
      const string version=fields[2];
      if(ArrayResize(rows,count-2)!=count-2)
         return "REPLAY_LENGTH_INVALID";
      for(int index=0; index<count-2; index++)
        {
         if(StringSplit(lines[index+2],',',fields)!=6)
            return "REPLAY_FORMAT";
         long closed=0;
         if(!AurumBridgeEpoch(fields[0],closed) || closed<=previous || closed%AURUM_BRIDGE_BAR_SECONDS!=0)
            return "REPLAY_TIME_INVALID";
         previous=closed;
         rows[index].closed_utc=closed;
         rows[index].valid=fields[1]=="VALID";
         AurumBridgeReset(rows[index].prediction);
         if(rows[index].valid)
           {
            if(AurumBridgeReadProbabilities(fields[2],fields[3],fields[4],fields[5],rows[index].prediction)!="BRIDGE_VALID")
               return "REPLAY_PROBABILITY_OR_ACTION_INVALID";
            rows[index].prediction.expiry_utc=closed+ttl;
           }
         else if(fields[1]!="INVALID" || fields[2]!="WAIT" || fields[3]!="-" || fields[4]!="-" || fields[5]!="-")
            return "REPLAY_ROW_INVALID";
        }
      model=version;
      return "REPLAY_LOADED";
     }

public:
   string Version() { return model; }

   string Load(const string hash,const string symbol,const int ttl)
     {
      model="";
      ArrayFree(rows);
      if(!AurumBridgeModelVersion(hash) || ttl<1 || ttl>AURUM_BRIDGE_BAR_SECONDS)
         return "REPLAY_SETTINGS_INVALID";
      const int handle=FileOpen("Aurum_oos_"+hash+".csv",FILE_READ|FILE_BIN|FILE_COMMON|FILE_SHARE_READ);
      if(handle==INVALID_HANDLE)
         return "REPLAY_UNAVAILABLE";
      const ulong size=FileSize(handle);
      uchar bytes[];
      const bool exact=size>0 && size<=AURUM_REPLAY_MAX_BYTES &&
                       FileReadArray(handle,bytes,0,(int)size)==(uint)size && FileSize(handle)==size;
      FileClose(handle);
      if(!exact)
         return "REPLAY_LENGTH_INVALID";
      for(int i=0; i<(int)size; i++)
         if(bytes[i]!=10 && (bytes[i]<33 || bytes[i]>126))
            return "REPLAY_FORMAT";
      const string payload=CharArrayToString(bytes,0,(int)size,CP_UTF8);
      if(AurumBridgeSha256(payload)!=hash)
         return "REPLAY_CHECKSUM";
      const string status=Parse(payload,symbol,ttl);
      if(status!="REPLAY_LOADED")
         ArrayFree(rows);
      return status;
     }

   string Read(const long server_open,const long server_close,const long server_now,const int offset,
               AurumBridgeSignal &prediction)
     {
      AurumBridgeReset(prediction);
      const long closed=server_close-offset;
      if(server_open<=0 || server_close-server_open!=AURUM_BRIDGE_BAR_SECONDS ||
         closed<=0 || closed%AURUM_BRIDGE_BAR_SECONDS!=0 || server_now<server_close)
         return "REPLAY_BAR_INVALID";
      int first=0,last=ArraySize(rows)-1;
      while(first<=last)
        {
         const int index=first+(last-first)/2;
         if(rows[index].closed_utc<closed)
            first=index+1;
         else if(rows[index].closed_utc>closed)
            last=index-1;
         else
           {
            if(!rows[index].valid)
               return "REPLAY_FEATURES_INVALID";
            if(server_now-offset>=rows[index].prediction.expiry_utc)
               return "REPLAY_STALE";
            prediction=rows[index].prediction;
            return "BRIDGE_VALID";
           }
        }
      return "REPLAY_BAR_MISSING";
     }
  };

#endif
