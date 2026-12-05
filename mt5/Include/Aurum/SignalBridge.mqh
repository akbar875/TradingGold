#ifndef AURUM_SIGNAL_BRIDGE_MQH
#define AURUM_SIGNAL_BRIDGE_MQH

#define AURUM_BRIDGE_MAX_BYTES 4096
#define AURUM_BRIDGE_FIELD_COUNT 15
#define AURUM_BRIDGE_BAR_SECONDS 900
#define AURUM_BRIDGE_HEADER "schema_version,model_version,account_login,server,symbol,timeframe,bar_open_time_utc,generated_at_utc,expiry_utc,action,p_buy,p_sell,p_wait,quality_status,checksum\n"

struct AurumBridgeContext
  {
   string account_login;
   string server;
   string symbol;
   long bar_open_utc;
   long now_utc;
   string model_version;
   long model_expiry_utc;
   int ttl_seconds;
  };

struct AurumBridgeSignal
  {
   string action;
   double p_buy;
   double p_sell;
   double p_wait;
   long expiry_utc;
  };

void AurumBridgeReset(AurumBridgeSignal &signal)
  {
   ZeroMemory(signal);
   signal.action="";
  }

string AurumBridgeSha256(const string value)
  {
   uchar bytes[],key[],digest[];
   const int length=StringToCharArray(value,bytes,0,WHOLE_ARRAY,CP_UTF8);
   if(length<=1 || ArrayResize(bytes,length-1)!=length-1 ||
      CryptEncode(CRYPT_HASH_SHA256,bytes,key,digest)!=32)
      return "";
   string hash="";
   for(int index=0; index<32; index++)
      hash+=StringFormat("%02x",(int)digest[index]);
   return hash;
  }

bool AurumBridgeDigits(const string value,const int minimum,const int maximum)
  {
   const int length=StringLen(value);
   if(length<minimum || length>maximum)
      return false;
   for(int index=0; index<length; index++)
     {
      const ushort character=StringGetCharacter(value,index);
      if(character<48 || character>57)
         return false;
     }
   return true;
  }

bool AurumBridgeText(const string value)
  {
   const int length=StringLen(value);
   if(length==0)
      return false;
   for(int index=0; index<length; index++)
     {
      const ushort character=StringGetCharacter(value,index);
      if(character<32 || character==127)
         return false;
     }
   return true;
  }

bool AurumBridgeModelVersion(const string value)
  {
   if(StringLen(value)!=64)
      return false;
   for(int digit=0; digit<64; digit++)
     {
      const ushort character=StringGetCharacter(value,digit);
      if((character<48 || character>57) && (character<97 || character>102))
         return false;
     }
   return true;
  }

string AurumBridgeFilename(const AurumBridgeContext &context)
  {
   if(!AurumBridgeDigits(context.account_login,1,20) || !AurumBridgeText(context.server) ||
      !AurumBridgeText(context.symbol))
      return "";
   const string key=AurumBridgeSha256(context.account_login+"\n"+context.server+"\n"+context.symbol);
   return key=="" ? "" : "Aurum_ml_v1_"+key+".csv";
  }

// The writer uses minimal CSV quoting and forbids newlines and control characters in values.
bool AurumBridgeColumns(const string record,string &fields[],int &checksum_separator)
  {
   const int length=StringLen(record);
   int position=0;
   for(int column=0; column<AURUM_BRIDGE_FIELD_COUNT; column++)
     {
      if(position>=length)
         return false;
      string value="";
      const bool quoted=StringGetCharacter(record,position)==34;
      bool closed=!quoted;
      bool needs_quotes=false;
      if(quoted)
         position++;
      while(position<length)
        {
         const ushort character=StringGetCharacter(record,position);
         if(character<32 || character==127)
            return false;
         if(!quoted && character==44)
            break;
         if(character==34)
           {
            if(!quoted)
               return false;
            position++;
            if(position==length || StringGetCharacter(record,position)!=34)
              {
               closed=true;
               break;
              }
            needs_quotes=true;
           }
         if(character==44)
            needs_quotes=true;
         value+=StringSubstr(record,position,1);
         position++;
        }
      if(!closed || quoted!=needs_quotes || value=="")
         return false;
      fields[column]=value;
      if(column==AURUM_BRIDGE_FIELD_COUNT-1)
         return position==length;
      if(position==length || StringGetCharacter(record,position)!=44)
         return false;
      checksum_separator=position++;
     }
   return false;
  }

bool AurumBridgeEpoch(const string value,long &epoch)
  {
   if(!AurumBridgeDigits(value,1,12) || (StringLen(value)>1 && StringGetCharacter(value,0)==48))
      return false;
   epoch=StringToInteger(value);
   return true;
  }

bool AurumBridgeProbability(const string token,double &value)
  {
   const int exponent=StringFind(token,"e");
   const string significand=exponent<0 ? token : StringSubstr(token,0,exponent);
   const int point=StringFind(significand,".");
   if(!AurumBridgeDigits(StringSubstr(significand,0,1),1,1))
      return false;
   if(point<0 ? StringLen(significand)!=1 :
      (point!=1 || !AurumBridgeDigits(StringSubstr(significand,2),1,17)))
      return false;
   if(exponent>=0 && (StringLen(token)<exponent+4 || StringGetCharacter(token,exponent+1)!=45 ||
      !AurumBridgeDigits(StringSubstr(token,exponent+2),2,3)))
      return false;
   value=StringToDouble(token);
   return MathIsValidNumber(value) && value>=0 && value<=1;
  }

string AurumBridgeReadProbabilities(const string action,const string buy,const string sell,
                                   const string wait,AurumBridgeSignal &signal)
  {
   double p_buy=0,p_sell=0,p_wait=0;
   if(!AurumBridgeProbability(buy,p_buy) || !AurumBridgeProbability(sell,p_sell) ||
      !AurumBridgeProbability(wait,p_wait) || MathAbs((p_buy+p_sell)+p_wait-1.0)>1e-6)
      return "BRIDGE_PROBABILITIES";
   string expected="WAIT";
   if(p_buy>p_sell && p_buy>p_wait)
      expected="BUY";
   else if(p_sell>p_buy && p_sell>p_wait)
      expected="SELL";
   if(action!=expected)
      return "BRIDGE_ACTION";
   signal.action=action;
   signal.p_buy=p_buy;
   signal.p_sell=p_sell;
   signal.p_wait=p_wait;
   return "BRIDGE_VALID";
  }

string AurumBridgeParse(const string payload,const AurumBridgeContext &context,
                        AurumBridgeSignal &signal)
  {
   AurumBridgeReset(signal);
   if(AurumBridgeFilename(context)=="")
      return "BRIDGE_CONTEXT_INVALID";
   const string header=AURUM_BRIDGE_HEADER;
   const int header_length=StringLen(header);
   const int length=StringLen(payload);
   if(length<=header_length+1 || StringSubstr(payload,0,header_length)!=header ||
      StringGetCharacter(payload,length-1)!=10)
      return "BRIDGE_FORMAT";
   const string record=StringSubstr(payload,header_length,length-header_length-1);
   string fields[AURUM_BRIDGE_FIELD_COUNT];
   int separator=0;
   if(!AurumBridgeColumns(record,fields,separator))
      return "BRIDGE_FORMAT";
   if(AurumBridgeSha256(StringSubstr(record,0,separator))!=fields[14])
      return "BRIDGE_CHECKSUM";
   if(fields[0]!="1.0")
      return "BRIDGE_SCHEMA";
   if(fields[2]!=context.account_login || fields[3]!=context.server ||
      fields[4]!=context.symbol || fields[5]!="M15")
      return "BRIDGE_CONTEXT_MISMATCH";
   if(fields[1]!=context.model_version || !AurumBridgeModelVersion(context.model_version))
      return "BRIDGE_MODEL_MISMATCH";
   if(fields[13]!="VALID")
      return "BRIDGE_QUALITY";
   long bar=0,generated=0,expiry=0;
   if(!AurumBridgeEpoch(fields[6],bar) || !AurumBridgeEpoch(fields[7],generated) ||
      !AurumBridgeEpoch(fields[8],expiry))
      return "BRIDGE_TIME_INVALID";
   const long closed=bar+AURUM_BRIDGE_BAR_SECONDS;
   if(bar!=context.bar_open_utc || bar%AURUM_BRIDGE_BAR_SECONDS!=0 ||
      generated<closed || generated>context.now_utc || expiry<=context.now_utc ||
      expiry>closed+context.ttl_seconds || expiry>closed+AURUM_BRIDGE_BAR_SECONDS ||
      expiry>context.model_expiry_utc)
      return "BRIDGE_STALE";
   const string outcome=AurumBridgeReadProbabilities(fields[9],fields[10],fields[11],fields[12],signal);
   if(outcome=="BRIDGE_VALID")
      signal.expiry_utc=expiry;
   return outcome;
  }

string AurumBridgeRead(const AurumBridgeContext &context,AurumBridgeSignal &signal)
  {
   AurumBridgeReset(signal);
   const string path=AurumBridgeFilename(context);
   if(path=="")
      return "BRIDGE_CONTEXT_INVALID";
   const string marker=StringSubstr(path,0,StringLen(path)-4)+".blocked";
   if(FileIsExist(marker,FILE_COMMON))
      return "BRIDGE_BLOCKED";
   const int handle=FileOpen(path,FILE_READ|FILE_BIN|FILE_COMMON|FILE_SHARE_READ);
   if(handle==INVALID_HANDLE)
      return "BRIDGE_UNAVAILABLE";
   const ulong size=FileSize(handle);
   uchar bytes[];
   const bool bounded=size>0 && size<=AURUM_BRIDGE_MAX_BYTES;
   const bool exact=bounded && FileReadArray(handle,bytes,0,(int)size)==(uint)size &&
                    FileTell(handle)==size && FileSize(handle)==size;
   FileClose(handle);
   if(FileIsExist(marker,FILE_COMMON))
      return "BRIDGE_BLOCKED";
   if(!bounded)
      return "BRIDGE_LENGTH";
   if(!exact)
      return "BRIDGE_FORMAT";
   const string payload=CharArrayToString(bytes,0,(int)size,CP_UTF8);
   uchar encoded[];
   if(StringToCharArray(payload,encoded,0,WHOLE_ARRAY,CP_UTF8)!=(int)size+1)
      return "BRIDGE_FORMAT";
   for(int index=0; index<(int)size; index++)
      if(bytes[index]!=encoded[index])
         return "BRIDGE_FORMAT";
   const string outcome=AurumBridgeParse(payload,context,signal);
   if(FileIsExist(marker,FILE_COMMON))
     {
      AurumBridgeReset(signal);
      return "BRIDGE_BLOCKED";
     }
   return outcome;
  }

#endif
