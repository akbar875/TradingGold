#ifndef AURUM_STATUS_MQH
#define AURUM_STATUS_MQH

string AurumFoundationStatus(const bool signal_only)
  {
   if(!TerminalInfoInteger(TERMINAL_CONNECTED))
      return "WAIT | MT5_DISCONNECTED";
   return signal_only ? "WAIT | SIGNAL_ONLY_MODE" : "WAIT | EXECUTION_WAIT";
  }

#endif
