#property strict

#include <Aurum/AuditJournal.mqh>

void OnStart()
  {
   const string suffix=AurumSignalDigest(IntegerToString(ChartID())+"|"+IntegerToString(GetTickCount64()));
   const string directory="Aurum\\audit-fixture-"+suffix+"\\";
   const string path=directory+"ea_AAAAAAAAAAAAAAAA_0";
   const string model="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
   const string signal="AUR1-0123456789ABCDEF";
   const string account="fixture-scope";
   AurumAuditEvent event;
   AurumAuditInit(event,"decision","WARN","BRIDGE_STALE","WAIT");
   event.bar_utc=900;
   event.model=model;
   event.model_status="BRIDGE_STALE";
   event.prediction_ref=AurumAuditPredictionReference("Aurum_ml_v1_fixture.csv",900,model);
   const string wait=AurumAuditRecord(event,account,"900",98765432,"AURUMTEST",1805);
   if(wait=="" || StringFind(wait,",***32,")<0 || StringFind(wait,"98765432")>=0 ||
      !AurumAuditAppend(path,wait,256) || !AurumAuditAppend(path,wait,256) ||
      !FileIsExist(path+"_1.csv",FILE_COMMON))
      return;

   const int file=FileOpen(path+"_1.csv",FILE_WRITE|FILE_BIN|FILE_COMMON);
   if(file==INVALID_HANDLE)
      return;
   FileWriteInteger(file,65,CHAR_VALUE);
   FileClose(file);
   AurumAuditInit(event,"entry","WARN","EXECUTION_CHECK_REJECTED","REJECTED");
   event.signal=signal;
   event.retcode=10016;
   const string reject=AurumAuditRecord(event,account,"entry",98765432,"AURUMTEST",1805);
   AurumAuditInit(event,"entry","INFO","EXECUTION_FILL_RECONCILED","FILLED");
   event.signal=signal;
   event.order=18;
   event.deal=20;
   event.position=21;
   const string fill=AurumAuditRecord(event,account,"entry",98765432,"AURUMTEST",1805);
   AurumAuditInit(event,"position","INFO","POSITION_STOP_CONFIRMED","CONFIRMED");
   event.signal=signal;
   event.ticket=43;
   event.position=21;
   event.sl_after=2400.25;
   const string stop=AurumAuditRecord(event,account,"stop",98765432,"AURUMTEST",1805);
   const string recovery=directory+"ea_BBBBBBBBBBBBBBBB_0";
   if(!AurumAuditAppend(path,reject,256) || !FileIsExist(path+"_2.csv",FILE_COMMON) ||
      !AurumAuditAppend(recovery,fill,1024) || !AurumAuditAppend(recovery,stop,1024) ||
      AurumAuditAppend(recovery,stop,1))
      return;
   if(!AurumAuditAlertDue(suffix,"FIRST",1805,300) || AurumAuditAlertDue(suffix,"FIRST",2104,300) ||
      !AurumAuditAlertDue(suffix,"SECOND",1806,300) || !AurumAuditAlertDue(suffix,"FIRST",2105,300))
      return;
   Print("AU027_NATIVE_PASS | ",directory);
  }
