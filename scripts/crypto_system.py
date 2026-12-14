#!/usr/bin/env python3
"""独立加密资产研究系统：CoinGecko公开数据和多模型分析；不交易。"""
import json
from datetime import datetime, timezone
from market_common import get, run_models, save_report
COINS=("bitcoin","ethereum")
def snapshot(coin):
    url=f"https://api.coingecko.com/api/v3/coins/{coin}/market_chart?vs_currency=usd&days=30&interval=daily"
    r=json.loads(get(url,headers={"Accept":"application/json"})); prices=r.get("prices",[])
    if len(prices)<2: raise ValueError("历史价格数据不足")
    vals=[float(x[1]) for x in prices]
    def avg(n): return round(sum(vals[-n:])/min(n,len(vals)),4)
    return {"asset":coin.upper(),"price_usd":vals[-1],
      "change_1d_pct":round((vals[-1]/vals[-2]-1)*100,3) if vals[-2] else None,
      "change_7d_pct":round((vals[-1]/vals[-8]-1)*100,3) if len(vals)>7 and vals[-8] else None,
      "sma7":avg(7),"sma30":avg(30),"as_of_ms":prices[-1][0],"source":"CoinGecko"}
def main():
    now=datetime.now(timezone.utc).isoformat(); assets=[]; errors=[]
    for c in COINS:
        try: assets.append(snapshot(c))
        except Exception as e: errors.append({"asset":c.upper(),"error":str(e)[:220]})
    context={"system":"加密资产研究系统","generated_at_utc":now,"assets":assets,"errors":errors}
    prompt=("请用中文作为谨慎的加密资产研究员，分析BTC/ETH的1日、7日变化及SMA7/SMA30，讨论趋势、波动、回撤风险和需要核实的因素。"
      "区分事实与推测，不得编造链上数据、资金流或新闻；给出多空情景、失效条件和风险观察点，不给个性化买卖指令。\n"+json.dumps(context,ensure_ascii=False))
    models=run_models(context,prompt)
    save_report("crypto","加密货币 AI 自动分析报告",context,models,"BTC、ETH","CoinGecko 公共 API")
    print(f"Crypto system complete: {len(assets)} assets; {sum(m['status']=='ok' for m in models)} models ready")
if __name__=="__main__": main()
