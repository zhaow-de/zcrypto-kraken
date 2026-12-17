# The down-market search's first steps

The scripts and figures behind the `[iter-220]` entries of `docs/research/10.phase4-decisions.md`: what Kraken futures cost to trade, what its non-crypto futures cost to hold, and whether a week of hurried buying on Binance shows on Kraken. All of it was read on 2026-12-16 from public endpoints and our own captured trades; no return of any trading rule was computed.

## What a Kraken futures trade costs

Basis points a side for a $1,000 market order: the 5 bp tier-1 taker fee plus half the gap between Kraken's hourly `slippage_1k` fill prices on the two sides. Hours from 2023-05-31, the first the route serves, to 2026-12-15, 31045 a coin. The violent hours are the 1 % with the largest liquidation volume in that coin's own contract.

| Coin | all hours | violent hours | two hours after | worst hour, 2025-10-10 18:00 to 2025-10-11 04:00 UTC | 2023 | 2026 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BTC | 5.3 | 5.7 | 5.4 | 7.3 | 5.6 | 5.2 |
| ETH | 5.6 | 6.2 | 5.8 | 14.0 | 6.2 | 5.5 |
| SOL | 6.5 | 7.9 | 7.2 | 12.9 | 8.7 | 6.1 |
| XRP | 6.6 | 8.3 | 7.4 | 28.0 | 7.5 | 6.4 |
| ADA | 8.1 | 10.0 | 9.2 | 141.9 | 10.8 | 7.9 |
| LINK | 8.1 | 10.0 | 9.1 | 58.8 | 10.5 | 7.4 |
| DOGE | 7.2 | 8.5 | 7.6 | 35.0 | 8.9 | 6.6 |
| LTC | 7.6 | 9.2 | 8.2 | 58.8 | 7.7 | 8.2 |
| DOT | 9.2 | 10.0 | 9.2 | 71.6 | 12.2 | 10.2 |
| AVAX | 8.8 | 10.2 | 9.0 | 176.6 | 13.5 | 7.7 |
| mean of ten | 7.3 | 8.6 | 7.8 | 60.5 | 9.2 | 7.1 |

- Not covered: any hour before 2023-05-31; how Kraken forms an hourly value (a sample or an average, unread); sizes above $1,000 beyond the `$10k` columns `table.py` prints; a fill inside the hour, which can be worse than the hour's value.

## What holding Kraken's non-crypto futures costs

Funding is what longs pay shorts, % of the position a year. Both columns drop the outer 1 % of hours each way; `PF_SPYXUSD`'s trade cost starts 2026-05-01, not at From.

| Market | Contract | From | Hours | Trade, bp a side | Funding, % a year |
| --- | --- | --- | ---: | ---: | ---: |
| gold | `PF_XAUUSD` | 2026-08-05 | 3180 | 7.8 | 15.9 |
| silver | `PF_XAGUSD` | 2026-07-23 | 3493 | 8.2 | 26.8 |
| copper | `PF_XCUUSD` | 2026-08-13 | 2989 | 21.4 | 5.8 |
| US oil (WTI) | `PF_WTIOILUSD` | 2026-05-28 | 4837 | 11.2 | -8.6 |
| Brent | `PF_BRENTOILUSD` | 2026-08-20 | 2821 | 14.3 | -36.2 |
| natural gas | `PF_NATGASUSD` | 2026-08-13 | 2989 | 21.2 | 73.2 |
| US Tech 100 | `PF_US100USD` | 2026-08-25 | 2700 | 24.5 | 41.6 |
| S&P 500 (SPYx) | `PF_SPYXUSD` | 2025-12-17 | 8721 | 11.1 | -11.6 |
| South Korea (EWY) | `PF_EWYUSD` | 2026-10-15 | 1477 | 23.8 | 21.5 |
| Brazil (EWZ) | `PF_EWZUSD` | 2026-10-21 | 1333 | 51.5 | 29.4 |

- BTC's contract reads 3.6 % a year from the same route, over its hours from 2025-12-17, the first the route returns, to the run, so the unit is read right.
- The slow trend's stop line was 6 × the cost a side plus the mean absolute gap between funding and the bill rate, above 2 % of NAV a year. It reads 27.0 for the ten markets, 27.6 for the six commodities and 13.4 for gold alone with the bill rate taken as 3 %, and 26.6, 27.2 and 12.4 at 4 %. The bill rate is assumed, not read; no value of it near either changes the answer.
- The line charges the gap whichever side is held. A rule that sat against the crowd would receive some of it, which months of funding cannot settle.
- Funding may settle as a market ages: silver's, by month and untrimmed, ran 31, 15 and 10 % a year from October to December 2026, gold's 18, 9 and 11 %.

## Whether a week of hurried buying is one market's or every market's

The rule: each day, the logarithm of taker-buy over taker-sell value across the last seven days, divided by the standard deviation of the last 30 daily values; long the top three of the ten coins, short the bottom three, one seventh of the book renewed each day.

| Check, fixed before it ran | Limit | Read |
| --- | --- | --- |
| cost a side, mean of the ten coins | at most 15 bp | 7.3, and 8.6 in violent hours |
| share of a leg replaced each week, 2022-07-01 to 2026-03-31 | at most 0.60 | 0.533 |
| share of a leg's days filled by its three commonest coins | at most 0.60 | 0.455 long, 0.400 short |
| mean rank correlation of the signal on Binance and on our captured Kraken EUR trades, 131 days from 2026-08-07 | at least 0.30 | **0.139** |

- The comparison works: the two venues' daily values agree best on the same day (mean correlation 0.182, above zero in all ten coins) and not at one or two days either way.
- Kraken's EUR trades are 1.7 to 6.9 % of the Binance value, coin by coin, so part of the disagreement is the noise of a small market.

## Inputs, and how far this reproduces

The fetched answers and scripts are under `.local/kept-from-tmp/down-market/`; the captured trades are the NAS's, their daily sums in `kraken_flow.json`. From those files the six scripts that fetch nothing print the figures above, `fund.py` BTC's and the monthly funding. `pull.py`, `tradfi.py`, `flow.py` and four rows of `fund.py` fetch afresh.

## The scripts

### `pull.py`

Fetches the hourly slippage and liquidation volume of the ten coins. sha256 `545e5b6ddf6c8a50f9c491dc67838d974232a1a7bdf3fa0cc517d3b7f562f124`, run from a scratch directory.

```python
import json, urllib.request, urllib.error, time, sys
def get(u):
    for k in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'research-client'}),timeout=30))
        except Exception as e: err=str(e)[:100]; time.sleep(2*(k+1))
    raise SystemExit('gave up: '+err)
C=['XBT','ETH','SOL','XRP','ADA','LINK','DOGE','LTC','DOT','AVAX']
END=1796083200+14*86400; out={}
for c in C:
    out[c]={}
    for typ in ('slippage','liquidation-volume'):
        rows={}; t=1640995200
        while t<END:
            d=get(f'https://futures.kraken.com/api/charts/v1/analytics/PF_{c}USD/{typ}?since={t}&to={min(t+60*86400,END)}&interval=3600')
            r=d.get('result')
            if r is None: print(c,typ,t,json.dumps(d)[:160]); break
            ts=r['timestamp']; x=r['data']
            if typ=='slippage':
                for i,s in enumerate(ts): rows[s]=[x['bid']['slippage_1k'][i],x['ask']['slippage_1k'][i],x['bid']['slippage_10k'][i],x['ask']['slippage_10k'][i]]
            else:
                v=x if isinstance(x,list) else x.get('volume') or list(x.values())[0]
                for i,s in enumerate(ts): rows[s]=v[i]
            t = (max(ts)+3600) if (r.get('more') and ts and max(ts)+3600>t) else t+60*86400
            time.sleep(0.15)
        out[c][typ]=rows; k=sorted(rows); print(c,typ,len(k), time.strftime('%Y-%m-%d',time.gmtime(k[0])) if k else None, time.strftime('%Y-%m-%d',time.gmtime(k[-1])) if k else None, rows[k[-1]] if k else None, flush=True)
json.dump(out,open('cost.json','w'))
```

### `table.py`

Prints the cost figures. sha256 `fcdb9eb00ca5bb2d98c6900cb2fdb8132d26dd7cacd90528d059b011e41b6172`, run beside it.

```python
import json, statistics as st, time
D=json.load(open('cost.json')); C=list(D)
def q(v,p): v=sorted(v); return v[min(len(v)-1,int(p*len(v)))]
cost={}
for c in C:
    cost[c]={}
    bad=0
    for k,(b1,a1,b10,a10) in D[c]['slippage'].items():
        try:
            b1,a1,b10,a10=map(float,(b1,a1,b10,a10)); m=(a1+b1)/2
            if m<=0 or a1<b1: bad+=1; continue
            cost[c][int(k)]=((a1-b1)/2/m*1e4,(a10-b10)/2/m*1e4)
        except (TypeError,ValueError): bad+=1
    cost[c]['bad']=bad
# violent hours: this coin's own liquidation volume, top 1 % and top 0.1 % of the hours the cost series covers
print('cost beyond mid for $1,000, basis points, WITHOUT the 5 bp fee; hours from 2023-05-31')
print(f"{'':5}{'hours':>7}{'bad':>5} | all: median mean p99 | top1% liq hours: mean p95 | 1h later mean | 2h later mean | top0.1%: mean max | $10k all mean / top1% mean")
for c in C:
    bad=cost[c].pop('bad'); s=cost[c]; L={int(k):float(v or 0) for k,v in D[c]['liquidation-volume'].items()}
    h=[k for k in s if k in L]; r=sorted(h,key=lambda k:-L[k]); t1=r[:len(r)//100]; t01=r[:len(r)//1000]
    f=lambda ks,i=0:[s[k][i] for k in ks if k in s]
    a=f(h)
    print(f"{c:5}{len(h):7}{bad:5} | {st.median(a):6.2f}{st.mean(a):7.2f}{q(a,.99):7.2f} | {st.mean(f(t1)):6.2f}{q(f(t1),.95):7.2f} | {st.mean(f([k+3600 for k in t1])):6.2f} | {st.mean(f([k+7200 for k in t1])):6.2f} | {st.mean(f(t01)):6.2f}{max(f(t01)):8.2f} | {st.mean(f(h,1)):6.2f} / {st.mean(f(t1,1)):6.2f}")
print('by year, mean of the hourly cost, bp:')
for c in C:
    y={}
    for k,v in cost[c].items(): y.setdefault(time.gmtime(k).tm_year,[]).append(v[0])
    print(c,{k:round(st.mean(v),2) for k,v in sorted(y.items())})
import calendar
t0=calendar.timegm((2025,10,10,18,0,0))
print('2025-10-10 18:00 to 2025-10-11 04:00 UTC, $1,000, bp:')
for c in C: print(c,[round(cost[c][t0+3600*i][0],1) if t0+3600*i in cost[c] else None for i in range(11)])
```

### `tradfi.py`

Fetches the non-crypto contracts; it reads the instruments list saved beside it. sha256 `711d67d73a2074ba39660a6e88fddfcc7e5058b0d70ddce19817076812523b7d`, run from the same directory.

```python
import json, urllib.request, time, statistics as st
def get(u):
    for k in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'research-client'}),timeout=30))
        except Exception as e: err=str(e)[:100]; time.sleep(2*(k+1))
    return {'err':err}
I=json.load(open('instruments.json'))
print('index and fund-like:',[(i['symbol'],i.get('category'),str(i['openingDate'])[:10]) for i in I if i.get('category') in('Indices','xStocks') or i.get('tradfi')])
m=next(i for i in I if i['symbol']=='PF_WTIOILUSD'); print({k:m[k] for k in ('description','contractSize','tags','tradfi','category','platformsPermitted','countriesBanned','mtf','retailMarginLevels','maxRelativeFundingRate','fundingRateCoefficient')})
want=[i['symbol'] for i in I if i.get('category') in('Commodities','Indices')]+['PF_EWYUSD','PF_EWZUSD']+[i['symbol'] for i in I if i.get('category')=='xStocks' and any(w in i['symbol'] for w in('SPY','QQQ','GLD'))]
now=int(time.time()); out={}
print('symbol | hours | $1k cost bp mean, median, p95 | weekend mean | funding % a year: mean, mean abs, n hours from')
for s in dict.fromkeys(want):
    t=1777593600; rows={}
    while t<now:
        r=get(f'https://futures.kraken.com/api/charts/v1/analytics/{s}/slippage?since={t}&to={min(t+60*86400,now)}&interval=3600').get('result')
        if r:
            for i,ts in enumerate(r['timestamp']):
                try: b,a=float(r['data']['bid']['slippage_1k'][i]),float(r['data']['ask']['slippage_1k'][i]); rows[ts]=(a-b)/(a+b)*1e4
                except (TypeError,ValueError): pass
        t+=60*86400; time.sleep(.1)
    f=get(f'https://futures.kraken.com/derivatives/api/v3/historical-funding-rates?symbol={s}').get('rates') or []
    rel=[(x['timestamp'],x['relativeFundingRate']) for x in f if x.get('relativeFundingRate') is not None]
    out[s]={'cost':rows,'funding':rel}; v=list(rows.values()); w=[c for k,c in rows.items() if time.gmtime(k).tm_wday>=5]
    if not v: print(s,'no cost rows',len(rel)); continue
    q=sorted(v); r=[x[1] for x in rel]
    print(s,len(v),round(st.mean(v),2),round(st.median(v),2),round(q[int(.95*len(q))],2),'|',round(st.mean(w),2) if w else None,'|',(round(st.mean(r)*8760*100,2),round(st.mean(map(abs,r))*8760*100,2),len(r),rel[0][0][:10]) if r else None,flush=True)
json.dump(out,open('tradfi.json','w'))
```

### `fund.py`

Prints the funding figures and their robustness cuts; its BTC, ETH, PAXG and XAUT rows are fetched as it runs. sha256 `0f6e66cf417e1999b5ab68b3779f91410dea444b667174a5c5f11d2b436cb582`, run beside it.

```python
import json, urllib.request, time, statistics as st
from collections import defaultdict
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'research-client'}),timeout=30))
D=json.load(open('tradfi.json')); A=8760*100
F={s:D[s]['funding'] for s in D}
for s in ('PF_XBTUSD','PF_ETHUSD','PF_PAXGUSD','PF_XAUTUSD'):
    r=get(f'https://futures.kraken.com/derivatives/api/v3/historical-funding-rates?symbol={s}')['rates']
    if s=='PF_XBTUSD':
        x=r[-1]; print('last BTC row',x)
    F[s]=[(x['timestamp'],x['relativeFundingRate']) for x in r if x.get('relativeFundingRate') is not None]
print('percent a year: mean | median | mean without the 1% largest and smallest hours | weekdays mean | after the first 30 days, mean | hours above 0 | by month')
res={}
for s,r in F.items():
    v=sorted(x[1] for x in r); n=len(v); k=n//100
    wd=[x[1] for x in r if time.strptime(x[0][:10],'%Y-%m-%d').tm_wday<5]; late=[x[1] for x in r[720:]]
    m=defaultdict(list)
    for t,x in r: m[t[:7]].append(x)
    res[s]=st.mean(v[k:n-k])*A
    print(f"{s:14} {st.mean(v)*A:7.1f} |{st.median(v)*A:7.1f} |{res[s]:7.1f} |{st.mean(wd)*A:7.1f} |{(st.mean(late)*A if late else float('nan')):7.1f} | {sum(x>0 for x in v)/n:.2f} |",' '.join(f"{a[2:]}:{st.mean(b)*A:.0f}" for a,b in sorted(m.items())))
```

### `stop.py`

Prints the slow trend's stop line. sha256 `da78aa1a2eca912100db6fe14b896b9483c2307850e3167a1d130f4448ac4a29`, run beside it.

```python
import json, statistics as st
D=json.load(open('tradfi.json')); A=8760*100
ten={'gold':'PF_XAUUSD','silver':'PF_XAGUSD','copper':'PF_XCUUSD','WTI':'PF_WTIOILUSD','Brent':'PF_BRENTOILUSD','gas':'PF_NATGASUSD','US100':'PF_US100USD','S&P':'PF_SPYXUSD','Korea':'PF_EWYUSD','Brazil':'PF_EWZUSD'}
for bill in (3.0,4.0):
    g={};c={}
    for n,s in ten.items():
        v=sorted(x[1] for x in D[s]['funding']); k=len(v)//100; g[n]=abs(st.mean(v[k:len(v)-k])*A-bill); q=sorted(D[s]['cost'].values()); k=len(q)//100; c[n]=(5+st.mean(q[k:len(q)-k]))/100
    print('bill',bill,'gap %/yr trimmed',{a:round(b,1) for a,b in g.items()}); print('  stop line: ten markets',round(6*st.mean(c.values())+st.mean(g.values()),1),'| six commodities',round(6*st.mean(list(c.values())[:6])+st.mean(list(g.values())[:6]),1),'| gold alone',round(6*c['gold']+g['gold'],1),'| median market',round(6*st.median(c.values())+st.median(g.values()),1),' against 2.0')
```

### `tables.py`

Prints the two cost tables above, the Market column aside. sha256 `9a8aa1ef1fa9b3ba95d90add2bed6f944f4306af00348ed1b81a355d0733b980`, run beside `pull.py`'s and `tradfi.py`'s answers.

```python
# Prints the derivations page's two cost tables from cost.json and tradfi.json, the 5 bp fee added.
import json, statistics as st, time, calendar
D=json.load(open('cost.json')); T=json.load(open('tradfi.json')); mean=st.mean
bp=lambda x:(float(x[1])-float(x[0]))/(float(x[1])+float(x[0]))*1e4+5
t0=calendar.timegm((2025,10,10,18,0,0)); rows=[]
for c in D:
    s={int(k):bp(v) for k,v in D[c]['slippage'].items()}; L={int(k):float(v or 0) for k,v in D[c]['liquidation-volume'].items()}
    h=[k for k in s if k in L]; top=sorted(h,key=lambda k:-L[k])[:len(h)//100]; m=lambda ks:mean(s[k] for k in ks if k in s)
    y=lambda a:mean(v for k,v in s.items() if time.gmtime(k).tm_year==a)
    rows.append((c.replace('XBT','BTC'),m(h),m(top),m([k+7200 for k in top]),max(s[t0+3600*i] for i in range(11)),y(2023),y(2026)))
for r in rows+[('mean of ten',*(mean(r[i] for r in rows) for i in range(1,7)))]: print('| '+r[0]+' | '+' | '.join(f'{x:.1f}' for x in r[1:])+' |')
trim=lambda v:mean(sorted(v)[len(v)//100:len(v)-len(v)//100])
for s in ('PF_XAUUSD','PF_XAGUSD','PF_XCUUSD','PF_WTIOILUSD','PF_BRENTOILUSD','PF_NATGASUSD','PF_US100USD','PF_SPYXUSD','PF_EWYUSD','PF_EWZUSD'):
    f=T[s]['funding']; print(f"{s} | {f[0][0][:10]} | {len(f)} | {5+trim(list(T[s]['cost'].values())):.1f} | {trim([x[1] for x in f])*876000:.1f} | trade cost from",time.strftime('%Y-%m-%d',time.gmtime(int(min(T[s]['cost'],key=int)))))
```

### `flow.py`

Fetches the daily volumes, the price columns dropped on read. sha256 `76f251cb5f586663db676b035ab99135254666b571f4aa8fdc43c460ccaea8c3`, run from the same directory.

```python
# daily taker-buy and total value from Binance's public spot bars; the price columns are dropped on read and never stored
import json, urllib.request, time, calendar
C=['BTC','ETH','SOL','XRP','ADA','LINK','DOGE','LTC','DOT','AVAX']
def get(u):
    for k in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'research-client'}),timeout=30))
        except Exception as e: err=str(e)[:120]; time.sleep(2*(k+1))
    raise SystemExit(err)
s0=calendar.timegm((2022,4,1,0,0,0))*1000; end=calendar.timegm((2026,12,15,0,0,0))*1000; out={}
for c in C:
    t=s0; rows={}
    while t<end:
        k=get(f'https://data-api.binance.vision/api/v3/klines?symbol={c}USDT&interval=1d&startTime={t}&endTime={end-1}&limit=1000')
        if not k: break
        for x in k: rows[time.strftime('%Y-%m-%d',time.gmtime(x[0]/1000))]=[float(x[7]),float(x[10])]
        t=k[-1][0]+86400000
    out[c]=rows; d=sorted(rows); print(c,len(rows),d[0],d[-1],'zero or one-sided days',sum(1 for v in rows.values() if not 0<v[1]<v[0]))
json.dump(out,open('flow.json','w'))
```

### `ranks.py`

Prints the buying-pressure book's turnover and variety. The page drops the one trailing space of its line 23, which the hash counts; sha256 `cfa3b89bac5c9d297546d7c0caa300141a7db24771586048ea2e665650b3cee4`, run beside it.

```python
# the rule's signal and legs from volumes alone; definitions fixed here before the first run:
# replaced = share of a leg's three names not in the same leg seven days later, averaged over both legs and all days
# top3 = the three commonest names' share of a leg's slots over the window, each leg apart
import json, math, statistics as st, datetime as dt, random
from collections import Counter
D=json.load(open('flow.json')); C=list(D)
def day(s): return dt.date.fromisoformat(s)
L={c:{day(k):math.log(v[1]/(v[0]-v[1])) for k,v in D[c].items()} for c in C}
def sig(c,d):  # known at 00:00 UTC of d: days d-30 .. d-1
    w=[d-dt.timedelta(i) for i in range(1,31)]
    if any(x not in L[c] for x in w): return None
    b=sum(D[c][(d-dt.timedelta(i)).isoformat()][1] for i in range(1,8)); t=sum(D[c][(d-dt.timedelta(i)).isoformat()][0] for i in range(1,8))
    return math.log(b/(t-b))/st.stdev([L[c][x] for x in w])
def legs(a,b):
    out={}; d=a
    while d<=b:
        s={c:sig(c,d) for c in C}; s={c:x for c,x in s.items() if x is not None}
        if len(s)>=8:
            o=sorted(s,key=lambda c:(-s[c],C.index(c))); out[d]=(o[:3],o[-3:])
        d+=dt.timedelta(1)
    return out
def report(a,b,label):
    g=legs(a,b); rep=[];
    for d in g:
        e=d+dt.timedelta(7)
        if e in g: rep+= [1-len(set(g[d][i])&set(g[e][i]))/3 for i in (0,1)]
    print(label,'days',len(g),'replaced a week',round(st.mean(rep),3))
    for i,n in ((0,'long'),(1,'short')):
        k=Counter(c for d in g for c in g[d][i]); tot=sum(k.values()); print('  ',n,'top3 share',round(sum(v for _,v in k.most_common(3))/tot,3),{c:round(v/len(g),2) for c,v in k.most_common()})
if __name__=='__main__':
    report(dt.date(2022,7,1),dt.date(2026,3,31),'judged window')
    for y,(a,b) in {2022:('2022-07-01','2022-12-31'),2023:('2023-01-01','2023-12-31'),2024:('2024-01-01','2024-12-31'),2025:('2025-01-01','2025-12-31'),2026:('2026-01-01','2026-03-31')}.items(): report(day(a),day(b),str(y))
```

### `kraken_flow.py`

Compares the signal on the two venues. sha256 `380d959e7c62d38afc93d7981448063128dca3d01050c0a9a068a40f857068ed`, run from a worktree root as `.tmp/downmarket/kraken_flow.py` with `PYTHONPATH=.`.

```python
# Stop line 4, its definition fixed before its first run: the rule's own signal (ln of taker-buy over taker-sell value over
# 7 days, divided by the standard deviation of the 30 daily values) computed on Kraken's captured EUR trades and on Binance's
# spot bars, Spearman across the ten coins at each day, averaged over every day both have. Stop under 0.3.
# Reported beside it, deciding nothing: the same without the division.
import json, math, sys, statistics as st, datetime as dt
from collections import defaultdict
from pathlib import Path
import polars as pl
from cli.archive.reader import canonical_segments
root = Path('/mnt/zhao-crypto'); out = Path('.tmp/downmarket/kraken_flow.json')
C = ['BTC', 'ETH', 'SOL', 'XRP', 'ADA', 'LINK', 'DOGE', 'LTC', 'DOT', 'AVAX']
if not out.exists():
    by = defaultdict(list)
    for pair, hour, p in canonical_segments(root / 'capture-segments', root / 'capture-reconciled', kind='trades'):
        base, quote = pair.split('/')
        if quote == 'EUR' and base in C: by[(base, hour.date().isoformat())].append(p)
    agg = {}
    for (base, d), ps in sorted(by.items()):
        f = pl.concat([pl.read_parquet(p, columns=['side', 'price', 'qty']) for p in ps]).group_by('side').agg((pl.col('price') * pl.col('qty')).sum().alias('v'))
        agg.setdefault(base, {})[d] = dict(f.iter_rows()) | {'hours': len(ps)}
    out.write_text(json.dumps(agg))
K = json.loads(out.read_text()); B = json.loads(Path('.tmp/downmarket/flow.json').read_text())
k = {c: {dt.date.fromisoformat(d): (v.get('buy', 0.0), v.get('sell', 0.0)) for d, v in K[c].items()} for c in C}
b = {c: {dt.date.fromisoformat(d): (v[1], v[0] - v[1]) for d, v in B[c].items()} for c in C}
def sig(x, c, d, norm):
    w = [d - dt.timedelta(i) for i in range(1, 31)]
    if any(t not in x[c] or min(x[c][t]) <= 0 for t in w): return None
    s = [sum(x[c][t][j] for t in w[:7]) for j in (0, 1)]
    return math.log(s[0] / s[1]) / (st.stdev([math.log(x[c][t][0] / x[c][t][1]) for t in w]) if norm else 1)
def rank(v): return pl.Series(v).rank().to_list()
days = sorted(set.intersection(*(set(k[c]) for c in C))); print('Kraken days', len(days), days[0], days[-1], 'hours a pair-day, median', st.median(v['hours'] for c in C for v in K[c].values()))
for norm in (True, False):
    r = []
    for d in [x + dt.timedelta(1) for x in days]:
        p = [(sig(k, c, d, norm), sig(b, c, d, norm)) for c in C]
        if any(None in x for x in p): continue
        r.append((d, st.correlation(rank([x[0] for x in p]), rank([x[1] for x in p]))))
    wk = r[::7]; print('divided' if norm else 'not divided', 'days', len(r), r[0][0] if r else None, r[-1][0] if r else None, 'mean rank correlation', round(st.mean(x[1] for x in r), 3), '| every seventh day', len(wk), round(st.mean(x[1] for x in wk), 3), '| share of days above 0:', round(sum(x[1] > 0 for x in r) / len(r), 2))
print('share of each coin\'s daily value on Kraken EUR against Binance USDT, median:', {c: round(st.median(sum(k[c][d]) / sum(b[c][d]) for d in days if d in b[c]), 4) for c in C})
```

### `kraken_flow_check.py`

Checks that comparison. sha256 `073342b8c517bdd34b624dc102ac1cc78175f06c89ad6ed2d76f4d6cecdeed97`, run the same way.

```python
# Instrument check on stop line 4, deciding nothing: do the two venues' DAILY buy/sell logs move together coin by coin, and
# most strongly on the same day? A wrong side or a shifted day would show as a negative or an off-zero peak.
import json, math, statistics as st, datetime as dt
from pathlib import Path
K=json.loads(Path('.tmp/downmarket/kraken_flow.json').read_text()); B=json.loads(Path('.tmp/downmarket/flow.json').read_text())
D=dt.date.fromisoformat
k={c:{D(d):math.log(v['buy']/v['sell']) for d,v in K[c].items() if v.get('buy') and v.get('sell') and v['hours']>=20} for c in K}
b={c:{D(d):math.log(v[1]/(v[0]-v[1])) for d,v in B[c].items()} for c in B}
def cor(c,lag):
    p=[(k[c][d],b[c][d+dt.timedelta(lag)]) for d in k[c] if d+dt.timedelta(lag) in b[c]]
    return st.correlation([x[0] for x in p],[x[1] for x in p])
for lag in (-2,-1,0,1,2): print('lag',lag,'mean over coins',round(st.mean(cor(c,lag) for c in B),3),{c:round(cor(c,lag),2) for c in B} if lag==0 else '')
print('sides seen',sorted({s for c in K for v in K[c].values() for s in v}),'days under 20 hours',sum(v['hours']<20 for c in K for v in K[c].values()))
```
