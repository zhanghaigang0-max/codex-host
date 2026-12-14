#!/usr/bin/env python3
"""独立美股研究系统：行情、技术指标和多模型分析；不交易。"""
import json
from datetime import datetime, timezone
from market_common import ROOT, get, run_models, save_report
SYMBOLS=("NVDA","QQQ","AAPL","MSFT","TSLA")
def snapshot(symbol):
    url=f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=6mo&interval=1d"
    r=json.loads(get(url))["chart"]["result"][0]; q=r["indicators"]["quote"][0]
    closes=[float(x) for x in q["close"] if x is not None]
    stamps=[t for t,c in zip(r["timestamp"],q["close"]) if c is not None]
    if not closes: raise ValueError("没有有效收盘价")
    def avg(n): return round(sum(closes[-n:])/min(n,len(closes)),4)
    ds=[closes[i]-closes[i-1] for i in range(1,len(closes))]
    gains=[max(x,0) for x in ds[-14:]]; losses=[max(-x,0) for x in ds[-14:]]
    ag=sum(gains)/max(1,len(gains)); al=sum(losses)/max(1,len(losses))
    rsi=100 if al==0 else round(100-100/(1+ag/al),2)
    return {"symbol":symbol,"close":closes[-1],"previous_close":closes[-2] if len(closes)>1 else None,
      "change_pct":round((closes[-1]/closes[-2]-1)*100,3) if len(closes)>1 and closes[-2] else None,
      "sma20":avg(20),"sma50":avg(50),"rsi14":rsi,
      "as_of":datetime.fromtimestamp(stamps[-1],timezone.utc).isoformat(),"source":"Yahoo Finance"}
def main():
    now=datetime.now(timezone.utc).isoformat(); assets=[]; errors=[]
    for s in SYMBOLS:
        try: assets.append(snapshot(s))
        except Exception as e: errors.append({"symbol":s,"error":str(e)[:200]})
    context={"system":"美股研究系统","generated_at_utc":now,"assets":assets,"errors":errors}
    prompt=("请用中文作为谨慎的美股研究员，逐只分析趋势、SMA20/SMA50、RSI14、风险和需核实信息。"
      "给出看多/中性/看空情景及失效条件；不得编造新闻或财报；技术指标不是买卖信号，不给个性化投资指令。\n"+json.dumps(context,ensure_ascii=False))
    models=run_models(context,prompt)
    save_report("stocks","美股 AI 自动分析报告",context,models,"NVDA、QQQ、AAPL、MSFT、TSLA","Yahoo Finance chart API")
    print(f"Stock system complete: {len(assets)} assets; {sum(m['status']=='ok' for m in models)} models ready")
if __name__=="__main__": main()
