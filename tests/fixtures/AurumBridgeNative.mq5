#property strict

#include <Aurum/SignalBridge.mqh>

bool ExpectBridge(const string payload,const AurumBridgeContext &context,const string expected)
  {
   AurumBridgeSignal signal;
   const string actual=AurumBridgeParse(payload,context,signal);
   if(actual==expected && (actual=="BRIDGE_VALID" ? signal.action=="BUY" :
      signal.action=="" && signal.expiry_utc==0 && signal.p_buy==0 && signal.p_sell==0 &&
      signal.p_wait==0))
      return true;
   PrintFormat("AU021_NATIVE_FAIL | expected=%s | actual=%s",expected,actual);
   return false;
  }

void OnStart()
  {
   const string model="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
   const string quote="\"";
   const string csv_server=quote+"Broker, "+quote+quote+"Démo"+quote+quote+quote;
   const string prefix="1.0,"+model+",98765432,"+csv_server+
                       ",XAUUSDm,M15,900,1805,1920,BUY,0.9999995,5e-07,0.0,VALID";
   const string payload=AURUM_BRIDGE_HEADER+prefix+
                        ",24996b8c3053b2c86fb0ee4e2ab14b6cf68fd0d9c90c5ba929a5b273621df49b\n";
   AurumBridgeContext context={"98765432","Broker, \"Démo\"","XAUUSDm",900,1810,model,1920,120};
   bool passed=ExpectBridge(payload,context,"BRIDGE_VALID");
   passed=ExpectBridge(StringSubstr(payload,0,StringLen(payload)-1),context,"BRIDGE_FORMAT") && passed;
   context.account_login="98765433";
   passed=ExpectBridge(payload,context,"BRIDGE_CONTEXT_MISMATCH") && passed;
   context.account_login="98765432";
   context.now_utc=1920;
   passed=ExpectBridge(payload,context,"BRIDGE_STALE") && passed;
   context.now_utc=1810;
   string corrupt=payload;
   StringReplace(corrupt,"0.9999995","0.9999996");
   passed=ExpectBridge(corrupt,context,"BRIDGE_CHECKSUM") && passed;
   const string unknown="2.0"+StringSubstr(prefix,3);
   passed=ExpectBridge(AURUM_BRIDGE_HEADER+unknown+","+AurumBridgeSha256(unknown)+"\n",
                       context,"BRIDGE_SCHEMA") && passed;
   if(passed)
      Print("AU021_NATIVE_PASS");
  }
