from crypto_t_bt import *
import warnings; warnings.filterwarnings("ignore")
def line(lbl,e): c,s,d=stats(e); return f"{lbl:28s} CAGR {c:7.1%} Sharpe {s:5.2f} maxDD {d:6.1%}"
for start in ["2017-01-01","2019-01-01","2021-07-01"]:
    print("== from",start)
    for m,lbl in [("T","T (long + short)"),("TL","T without shorts"),("L","L"),("A","A (no filter)")]:
        e,tr=run(m,start=start); print(line(lbl,e), f"trades {len(tr)}")
    print(line("Hold BTC",hold(start)))
print("== T short side by year (R per trade)")
e,tr=run("T"); tr["R"]=tr.pnl/tr.risk; tr["y"]=pd.to_datetime(tr.exit).dt.year
print(tr[tr.side<0].groupby("y").R.agg(["size","mean","sum"]).round(2).T.to_string())
print("== T long side by year"); print(tr[tr.side>0].groupby("y").R.agg(["size","mean","sum"]).round(2).T.to_string())
print("== T sensitivity (from 2017)")
for kw in [dict(ma=30),dict(ma=100),dict(ma=200),dict(look=10),dict(look=40),dict(risk=0.05,cap=0.15),dict(shorts_receive=False,funding_h=1.5e-5),dict(trail_atr=2.0),dict(trail_atr=4.0)]:
    e,_=run("T",**kw); print(line(str(kw),e))
