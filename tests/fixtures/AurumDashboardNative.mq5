#property strict

#include <Aurum/DashboardSnapshot.mqh>

void OnStart()
  {
   AurumDashboardSnapshot snapshot;
   snapshot.Open();
   const string path="Aurum\\dashboard_"+AurumSignalDigest(TerminalInfoString(TERMINAL_DATA_PATH))+
                     "_"+IntegerToString(ChartID())+".json";
   const long now=(long)TimeGMT();
   const string identity="\"symbol\":\"AURUMTEST\",\"timeframe\":\"M15\",\"mode\":\"SIGNAL_ONLY\","+
                         "\"connected\":false,\"account\":{\"login\":\""+
                         AurumDashboardMask("99991234")+"\",\"server\":\""+AurumDashboardMask("Fixture-A1")+
                         "\",\"type\":\"UNKNOWN\",\"leverage\":0}";
   const string status=",\"action\":\"WAIT\",\"decision_utc\":null,\"expiry_utc\":null,\"plan\":null,"+
                       "\"market\":null,\"ai\":{\"required\":false,\"status\":\"ML_NOT_EVALUATED\",\"prediction\":null},"+
                       "\"safety\":{\"kill_switch\":false,\"news_required\":true,\"news\":\"UNKNOWN\","+
                       "\"spread\":\"UNKNOWN\",\"session\":\"UNKNOWN\",\"risk\":null}";
   const string quoted=","+"\"fixture_text\":"+AurumDashboardText("emas \"lokal\"\n\\\x00e9");
   snapshot.Publish(now,"FIRST",identity+status+",\"reasons\":[\"FIRST\"]");
   snapshot.Publish(now,"SECOND",identity+status+quoted+",\"reasons\":[\"SECOND\"]");
   const bool copied=FileCopy(path,FILE_COMMON,"AurumDashboardNative.json",FILE_REWRITE);
   snapshot.Close();
   const bool removed=!FileIsExist(path,FILE_COMMON) && !FileIsExist(path+".tmp",FILE_COMMON);
   Print(copied && removed ? "AU026_NATIVE_PASS" : "AU026_NATIVE_FAIL");
  }
