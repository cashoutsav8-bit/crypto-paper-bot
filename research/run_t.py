from crypto_t_bt import *
res={}
for m in ["T","A","L"]:
    e,tr=run(m, ma20_filter=(m=="L")); res[m]=(e,tr)
    c,s,d=stats(e); print(f"{m}: CAGR {c:7.1%} Sharpe {s:5.2f} maxDD {d:6.1%} trades {len(tr)} (short {int((tr.side<0).sum())})")
for name,h in [("Hold BTC",hold()),("Hold BTC+ETH+XRP",hold(coins=("BTC","ETH","XRP")))]:
    c,s,d=stats(h); print(f"{name}: CAGR {c:7.1%} Sharpe {s:5.2f} maxDD {d:6.1%}")
e=res["T"][0]; a=res["A"][0]; b=hold()
y=pd.DataFrame({"T":e.resample("YE").last(),"A":a.resample("YE").last(),"BTC":b.resample("YE").last()})
y=pd.concat([pd.DataFrame({"T":[1],"A":[1],"BTC":[1]},index=[pd.Timestamp("2016-12-31")]),y]).pct_change().dropna()
y.index=y.index.year; print((y*100).round(1).to_string())
tr=res["T"][1]; tr["R"]=tr.pnl/tr.risk
print(tr.groupby("side").agg(n=("R","size"),win=("R",lambda x:(x>0).mean()),avgR=("R","mean"),pnl=("pnl","sum")).round(2))
pd.DataFrame({"T":e,"A":a,"BTC":b}).to_csv("crypto_equity.csv")
