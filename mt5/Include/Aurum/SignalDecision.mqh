#ifndef AURUM_SIGNAL_DECISION_MQH
#define AURUM_SIGNAL_DECISION_MQH

#include <Aurum/Signals.mqh>

// Use a recent broker quote to reject an untrustworthy server clock estimate.
bool AurumSignalUtc(const long server_now,const long now_utc,const long quote_time,
                    const long server_open,const long server_close,const int max_quote_age,
                    long &bar_open_utc,long &utc_offset)
  {
   bar_open_utc=0;
   utc_offset=0;
   const int seconds=PeriodSeconds(PERIOD_M15);
   if(server_open<=0 || server_close-server_open!=seconds || now_utc<=0 ||
      quote_time<server_close || quote_time>server_now ||
      server_now-quote_time>max_quote_age || server_now-server_close>=seconds)
      return false;
   const long difference=server_now-now_utc;
   // Broker civil offsets occur in 15-minute steps. Allow two clock-sampling seconds.
   const long offset=((difference+(difference<0 ? -450 : 450))/900)*900;
   const long utc_open=server_open-offset;
   if(offset < -12*3600 || offset > 14*3600 || MathAbs(difference-offset)>2 ||
      utc_open<=0 || utc_open%seconds!=0 || now_utc<utc_open+seconds ||
      now_utc-utc_open>=2*seconds)
      return false;
   bar_open_utc=utc_open;
   utc_offset=offset;
   return true;
  }

string AurumDecisionAction(const AurumSignalResult &result,const bool plan_valid,const bool sizing_valid)
  {
   if(result.reason_count!=0 || result.signal_id=="" || !plan_valid || !sizing_valid)
      return "WAIT";
   if(result.candidate.action==SETUP_BUY)
      return "BUY";
   if(result.candidate.action==SETUP_SELL)
      return "SELL";
   return "WAIT";
  }

string AurumAIBlock(const bool required,const string bridge_status,const string model_action,
                    const AurumSignalResult &result)
  {
   if(bridge_status!="BRIDGE_VALID")
     {
      if(!required)
         return "";
      return bridge_status=="" ? "ML_STATUS_INVALID" : bridge_status;
     }
   if(model_action=="WAIT")
      return "ML_WAIT";
   if(model_action!="BUY" && model_action!="SELL")
      return "ML_ACTION_INVALID";
   if(result.signal_id!="" &&
      ((model_action=="BUY" && result.candidate.action!=SETUP_BUY) ||
       (model_action=="SELL" && result.candidate.action!=SETUP_SELL)))
      return "ML_DISAGREES";
   return "";
  }

string AurumRecheckAI(const bool required,const string previous_status,const string current_status,
                      const string model_action,const AurumSignalResult &result)
  {
   const string block=AurumAIBlock(required,current_status,model_action,result);
   if(block!="")
      return block;
   if((previous_status=="BRIDGE_VALID")!=(current_status=="BRIDGE_VALID"))
      return "ML_CONTEXT_CHANGED";
   return "";
  }

#endif
