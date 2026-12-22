"""Offline checks for the included decision rules, never a platform-wide spending cap."""
def allowed(*,free=False,auto_charge=True,within_quota=False):
    return free is True and auto_charge is False and within_quota is True

def classify(events,seen,remind_after=None):
    # Caller commits returned keys only after the internal handoff succeeds.
    updates=set(seen);output=[]
    for e in events:
        if e.get('replied') or not (e.get('action') or e.get('approved')): continue
        label='承認済み未送信' if e.get('approved') else '再確認' if remind_after is not None and e.get('hours',0)>=remind_after else '要対応'
        k=(e['service'],e['key'],label)
        if k not in updates:
            output.append(k);updates.add(k)
    return output,updates
if __name__=='__main__':
    values=[allowed(),allowed(free=False,auto_charge=False,within_quota=True),
            allowed(free=True,auto_charge=True,within_quota=True),
            allowed(free=True,auto_charge=False,within_quota=False),
            allowed(free=True,auto_charge=False,within_quota=True)]
    if values!=[False,False,False,False,True]:raise SystemExit('判定不一致')
    sample=[dict(key=str(i),service='mock',action=True,approved=i==1,replied=i==2,hours=30) for i in range(3)]
    first,seen=classify(sample,set())
    if len(first)!=2 or classify(sample,seen)[0] or classify([],seen)[0]:raise SystemExit('重複判定不一致')
    print('模擬テスト合格 ／ 料金判定5件・返信済み除外・未送信・重複防止・新着なし')
