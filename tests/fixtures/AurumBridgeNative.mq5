#property strict

#include <Aurum/SignalBridge.mqh>
#include <Aurum/SignalDecision.mqh>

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

bool ExpectDecision(AurumBridgeContext &context,const string prediction_fields,const string expected)
  {
   const string row="1.0,"+context.model_version+","+context.account_login+
                    ",Test-Server,XAUUSDm,M15,900,1805,1920,"+prediction_fields+",VALID";
   const string payload=AURUM_BRIDGE_HEADER+row+","+AurumBridgeSha256(row)+"\n";
   AurumBridgeSignal prediction;
   const string bridge=AurumBridgeParse(payload,context,prediction);
   AurumSignalResult decision;
   ZeroMemory(decision);
   decision.signal_id="fixture";
   decision.candidate.action=expected=="SELL" ? SETUP_SELL : SETUP_BUY;
   const string block=AurumAIBlock(true,bridge,prediction.action,decision);
   if(block!="")
      AurumAddSignalReason(decision,block);
   const string actual=AurumDecisionAction(decision,true,true);
   if(actual==expected && (context.now_utc<1920 ? bridge=="BRIDGE_VALID" :
      AurumRecheckAI(true,"BRIDGE_VALID",bridge,prediction.action,decision)=="BRIDGE_STALE"))
      return true;
   PrintFormat("AU022_NATIVE_FAIL | expected=%s | actual=%s | bridge=%s",expected,actual,bridge);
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

   context.server="Test-Server";
   long open_utc,offset;
   bool decision_pass=AurumSignalUtc(9010,1810,9009,8100,9000,30,open_utc,offset) &&
                      open_utc==900 && offset==7200;
   if(!decision_pass)
      Print("AU022_NATIVE_FAIL | UTC mapping");
   decision_pass=ExpectDecision(context,"BUY,0.8,0.1,0.1","BUY") && decision_pass;
   decision_pass=ExpectDecision(context,"SELL,0.1,0.8,0.1","SELL") && decision_pass;
   decision_pass=ExpectDecision(context,"SELL,0.1,0.8,0.1","WAIT") && decision_pass;
   decision_pass=ExpectDecision(context,"WAIT,0.1,0.1,0.8","WAIT") && decision_pass;
   context.now_utc=1920;
   decision_pass=ExpectDecision(context,"BUY,0.8,0.1,0.1","WAIT") && decision_pass;
   if(decision_pass)
      Print("AU022_NATIVE_PASS");
  }
