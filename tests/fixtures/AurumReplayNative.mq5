#property strict

#include <Aurum/TesterReplay.mqh>

input string ReplayHash="";
input string CorruptHash="";
input string DuplicateHash="";

void OnStart()
  {
   AurumTesterReplay replay;
   AurumBridgeSignal prediction;
   const string symbol="AURUMTEST";
   const long first=D'2026.12.03 10:15:00';
   const int offset=3600;
   if(replay.Load(ReplayHash,symbol,120)!="REPLAY_LOADED" ||
      replay.Read(first-900,first,first,offset,prediction)!="BRIDGE_VALID" ||
      prediction.action!="BUY" || MathAbs(prediction.p_buy-0.7)>1e-12 ||
      replay.Read(first,first+900,first+900,offset,prediction)!="BRIDGE_VALID" || prediction.action!="SELL" ||
      replay.Read(first+900,first+1800,first+1800,offset,prediction)!="BRIDGE_VALID" || prediction.action!="WAIT" ||
      replay.Read(first+1800,first+2700,first+2700,offset,prediction)!="REPLAY_FEATURES_INVALID" ||
      prediction.action!="" ||
      replay.Read(first+2700,first+3600,first+3600,offset,prediction)!="REPLAY_BAR_MISSING" ||
      replay.Read(first-900,first,first+120,offset,prediction)!="REPLAY_STALE" ||
      replay.Read(first-1800,first,first,offset,prediction)!="REPLAY_BAR_INVALID" ||
      replay.Load(ReplayHash,"XAUUSD",120)!="REPLAY_CONTEXT_MISMATCH" ||
      replay.Load(CorruptHash,symbol,120)!="REPLAY_CHECKSUM" ||
      replay.Load(DuplicateHash,symbol,120)!="REPLAY_TIME_INVALID" ||
      replay.Read(first-900,first,first,offset,prediction)!="REPLAY_BAR_MISSING")
     {
      Print("AU024_NATIVE_FAIL");
      TerminalClose(1);
      return;
     }
   Print("AU024_NATIVE_PASS | ",ReplayHash);
   TerminalClose(0);
  }
