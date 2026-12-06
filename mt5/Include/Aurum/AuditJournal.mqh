#ifndef AURUM_AUDIT_JOURNAL_MQH
#define AURUM_AUDIT_JOURNAL_MQH

#include <Aurum/Signals.mqh>
#include <Aurum/SignalBridge.mqh>

#define AURUM_AUDIT_SEGMENT_BYTES 1048576

struct AurumAuditEvent
  {
   string kind;
   string level;
   string reason;
   string result;
   string signal;
   string model;
   string model_status;
   string reasons;
   string symbol;
   string prediction_ref;
   long bar_utc;
   ulong order;
   ulong deal;
   ulong ticket;
   ulong position;
   uint retcode;
   double sl_before;
   double sl_after;
  };

void AurumAuditInit(AurumAuditEvent &event,const string kind,const string level,
                    const string reason,const string result)
  {
   ZeroMemory(event);
   event.kind=kind;
   event.level=level;
   event.reason=reason;
   event.result=result;
  }

// Store allowlisted tokens only. Broker comments, paths, scope, and exception text stay out.
string AurumAuditToken(const string value,const int maximum,const string punctuation="")
  {
   if(StringLen(value)>maximum)
      return "";
   for(int i=0;i<StringLen(value);++i)
     {
      const ushort c=StringGetCharacter(value,i);
      if(!((c>='A' && c<='Z') || (c>='a' && c<='z') || (c>='0' && c<='9')) &&
         StringFind(punctuation,ShortToString(c))<0)
         return "";
     }
   return value;
  }

string AurumAuditMask(const long login)
  {
   const string value=IntegerToString(login);
   return login>99 ? "***"+StringSubstr(value,StringLen(value)-2) : "***";
  }

string AurumAuditUlong(const ulong value)
  {
   return value==0 ? "" : StringFormat("%I64u",value);
  }

string AurumAuditPrice(const double value)
  {
   return MathIsValidNumber(value) && value>0 && value!=EMPTY_VALUE ? StringFormat("%.17g",value) : "";
  }

string AurumAuditPredictionReference(const string bridge_name,const long bar,const string model)
  {
   if(bridge_name=="" || bar<=0 || !AurumBridgeModelVersion(model))
      return "";
   string reference=StringSubstr(AurumBridgeSha256(StringSubstr(bridge_name,0,StringLen(bridge_name)-4)+"|"+
                                                  IntegerToString(bar)+"|"+model),0,16);
   StringToUpper(reference);
   return reference;
  }

bool AurumAuditAppend(const string base,const string line,const uint maximum)
  {
   uchar bytes[];
   const int length=StringToCharArray(line,bytes,0,WHOLE_ARRAY,CP_UTF8)-1;
   if(length<=0 || (uint)length>maximum)
      return false;
   for(int segment=0;segment<1000;++segment)
     {
      const string path=base+"_"+IntegerToString(segment)+".csv";
      const int file=FileOpen(path,FILE_READ|FILE_WRITE|FILE_BIN|FILE_COMMON|FILE_SHARE_READ);
      if(file==INVALID_HANDLE)
         return false;
      const ulong size=FileSize(file);
      bool complete=true;
      if(size!=0)
         complete=FileSeek(file,-1,SEEK_END) && FileReadInteger(file,CHAR_VALUE)==10;
      if(!complete || size+(uint)length>maximum)
        {
         FileClose(file);
         continue;
        }
      ResetLastError();
      const bool written=FileSeek(file,0,SEEK_END) &&
                         FileWriteArray(file,bytes,0,length)==(uint)length;
      FileFlush(file);
      const bool flushed=GetLastError()==0;
      FileClose(file);
      return written && flushed;
     }
   return false;
  }

string AurumAuditRecord(const AurumAuditEvent &event,const string account,const string identity,
                        const long login,const string chart_symbol,const datetime now)
  {
   if(now<=0 || account=="" || identity=="")
      return "";
   if(AurumAuditToken(event.reason,64,"_")=="" || AurumAuditToken(event.result,32,"_")=="" ||
      AurumAuditToken(event.kind,16)=="" || AurumAuditToken(event.level,16)=="")
      return "";
   string symbol=AurumAuditToken(event.symbol=="" ? chart_symbol : event.symbol,64,"._-");
   if(symbol!="" && AurumAuditToken(StringSubstr(symbol,0,1),1)=="")
      symbol="";
   const string fields="ea,"+event.level+","+event.kind+","+event.reason+","+event.result+","+
                       AurumAuditMask(login)+","+symbol+",EA_3.00,"+
                       AurumAuditToken(event.model,64)+","+AurumAuditToken(event.model_status,64,"_")+","+
                       AurumAuditToken(event.signal,64,"-")+","+
                       AurumAuditUlong(event.bar_utc>0 ? (ulong)event.bar_utc : 0)+","+AurumAuditUlong(event.order)+","+
                       AurumAuditUlong(event.deal)+","+AurumAuditUlong(event.ticket)+","+
                       AurumAuditUlong(event.position)+","+AurumAuditUlong(event.retcode)+","+
                       AurumAuditPrice(event.sl_before)+","+AurumAuditPrice(event.sl_after)+","+
                       AurumAuditToken(event.reasons,1024,"_|")+","+AurumSignalDigest(account+"|"+identity)+","+
                       AurumAuditToken(event.prediction_ref,16);
   // The timestamp is excluded so a retried observation has the same event ID.
   const string id=AurumSignalDigest(account+"|"+identity+"|"+fields);
   return "1,"+IntegerToString(now)+","+id+","+fields+"\n";
  }

bool AurumAuditWrite(const AurumAuditEvent &event,const string account,const string identity)
  {
   if(MQLInfoInteger(MQL_TESTER))
      return true;
   const datetime now=TimeGMT();
   const string record=AurumAuditRecord(event,account,identity,AccountInfoInteger(ACCOUNT_LOGIN),_Symbol,now);
   if(record=="")
      return false;
   const string stream=AurumSignalDigest(TerminalInfoString(TERMINAL_DATA_PATH)+"|"+IntegerToString(ChartID()));
   const string base="Aurum\\audit\\ea_"+stream+"_"+IntegerToString((long)now/86400);
   return AurumAuditAppend(base,record,AURUM_AUDIT_SEGMENT_BYTES);
  }

bool AurumAuditWriteChecked(const AurumAuditEvent &event,const string account,const string identity)
  {
   static datetime last_error=0;
   static string last_id="";
   // Cache only successful writes. A transient sharing or storage failure can recover.
   const string key=account+"|"+event.kind+"|"+identity+"|"+event.result;
   if(event.kind=="telemetry" && key==last_id)
      return true;
   if(AurumAuditWrite(event,account,identity))
     {
      if(event.kind=="telemetry")
         last_id=key;
      return true;
     }
   const datetime now=TimeGMT();
   if(last_error==0 || now<last_error || now-last_error>=60)
     {
      Print("AURUM_AUDIT | AUDIT_WRITE_FAILED");
      last_error=now;
     }
   return false;
  }

bool AurumAuditAlertDue(const string scope,const string reason,const datetime now,const int cooldown)
  {
   if(MQLInfoInteger(MQL_TESTER) || now<=0 || cooldown<=0)
      return false;
   const string key="Aurum.Audit.Alert."+AurumSignalDigest(scope+"|"+reason);
   const int lock=FileOpen("Aurum_audit_alert.lock",FILE_READ|FILE_WRITE|FILE_BIN);
   if(lock==INVALID_HANDLE)
      return false;
   double last=0;
   bool due;
   if(!GlobalVariableGet(key,last))
      due=GlobalVariableSet(key,(double)now)!=0;
   else
      due=(now<last || now-last>=cooldown) && GlobalVariableSetOnCondition(key,(double)now,last);
   FileClose(lock);
   return due;
  }

#endif
