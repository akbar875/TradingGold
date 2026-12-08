#ifndef AURUM_DASHBOARD_SNAPSHOT_MQH
#define AURUM_DASHBOARD_SNAPSHOT_MQH

#include <Aurum/Signals.mqh>

string AurumDashboardText(const string value)
  {
   string quoted="\"";
   for(int i=0;i<StringLen(value);++i)
     {
      const ushort character=StringGetCharacter(value,i);
      if(character=='"' || character=='\\')
         quoted+="\\";
      if(character<32)
         quoted+=StringFormat("\\u%04x",character);
      else
         quoted+=ShortToString(character);
     }
   return quoted+"\"";
  }

string AurumDashboardBool(const bool value)
  {
   return value ? "true" : "false";
  }

string AurumDashboardNumber(const double value)
  {
   return MathIsValidNumber(value) && value!=EMPTY_VALUE ? StringFormat("%.17g",value) : "null";
  }

string AurumDashboardMask(const string value)
  {
   const int length=StringLen(value);
   if(length<=2)
      return "***";
   const string tail=StringSubstr(value,length-2);
   for(int i=0;i<2;++i)
     {
      const ushort c=StringGetCharacter(tail,i);
      if(!((c>='0' && c<='9') || (c>='A' && c<='Z') || (c>='a' && c<='z')))
         return "***";
     }
   return "***"+tail;
  }

class AurumDashboardSnapshot
  {
private:
   string m_path;
   string m_key;
   long m_last_write;
   long m_last_error;

public:
   void Open()
     {
      m_path="Aurum\\dashboard_"+AurumSignalDigest(TerminalInfoString(TERMINAL_DATA_PATH))+
             "_"+IntegerToString(ChartID())+".json";
      m_key="";
      m_last_write=0;
      m_last_error=0;
      Print("AURUM_DASHBOARD | Common Files | ",m_path);
     }

   void Publish(const long now,const string key,const string body)
     {
      if(m_path=="" || now<=0 || (key==m_key && now>=m_last_write && now-m_last_write<5))
         return;
      const string staging=m_path+".tmp";
      const string payload="{\"kind\":\"aurum-dashboard\",\"schema_version\":1,\"observed_utc\":"+
                           IntegerToString(now)+","+body+"}\n";
      const int handle=FileOpen(staging,FILE_WRITE|FILE_BIN|FILE_COMMON);
      bool written=false;
      if(handle!=INVALID_HANDLE)
        {
         uchar bytes[];
         const int length=StringToCharArray(payload,bytes,0,WHOLE_ARRAY,CP_UTF8)-1;
         written=length>0 && FileWriteArray(handle,bytes,0,length)==(uint)length;
         FileFlush(handle);
         FileClose(handle);
        }
      if(written && FileMove(staging,FILE_COMMON,m_path,FILE_COMMON|FILE_REWRITE))
        {
         m_key=key;
         m_last_write=now;
         return;
        }
      FileDelete(staging,FILE_COMMON);
      FileDelete(m_path,FILE_COMMON);
      m_key="";
      if(m_last_error==0 || now-m_last_error>=60)
        {
         Print("AURUM_DASHBOARD | SNAPSHOT_WRITE_FAILED");
         m_last_error=now;
        }
     }

   void Close()
     {
      if(m_path=="")
         return;
      FileDelete(m_path,FILE_COMMON);
      FileDelete(m_path+".tmp",FILE_COMMON);
      m_path="";
     }
  };

#endif
