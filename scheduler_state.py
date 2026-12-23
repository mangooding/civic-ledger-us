"""Record successful registration for the dashboard, without launching a shell from HTTP."""
import sys
import portal as P
if __name__=='__main__':
    P.initialize()
    with P.database(True) as db:
        state='Windows · CivicLedgerUS-Daily · 每 15 分钟检查一次' if sys.argv[1]=='on' else 'Windows 任务已移除'
        P.setflag(db,'scheduler',state)
        P.audit(db,'计划任务',state)
