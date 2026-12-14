#!/usr/bin/env python3
"""Daily AI workbench: public product trend signals + market snapshots + optional model analysis."""
import json, os, csv, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"; REPORTS=ROOT/"reports"
UA="Mozilla/5.0 (compatible; AIWorkbench/1.0)"

def get(url, headers=None, timeout=25):
    h={"User-Agent":UA,"Accept":"*/*"}
    if headers: h.update(headers)
    req=urllib.request.Request(url,headers=h)
    with urllib.request.urlopen(req,timeout=timeout) as r: return r.read()

def product_trends():
    items=[]; sources=[]
    for geo in ("US","GB","BR","SG"):
        try:
            root=ET.fromstring(get("https://trends.google.com/trending/rss?geo="+geo))
            for node in root.findall(".//item")[:12]:
                title=(node.findtext("title") or "").strip()
                if title: items.append({"market":geo,"query":title,"source":"Google Trends RSS","published":(node.findtext("pubDate") or "").strip()})
            sources.append({"market":geo,"status":"ok"})
        except Exception as e: sources.append({"market":geo,"status":"unavailable","detail":str(e)[:180]})
    seen=set(); unique=[]
    for x in items:
        k=(x["market"],x["query"].lower())
        if k not in seen: seen.add(k); unique.append(x)
    return {"items":unique,"sources":sources,"caveat":"搜索热度不是商品销量、购买意向或利润证明，必须人工验证。"}

def market_snapshot():
    items=[]; errors=[]
    for symbol in ("NVDA","QQQ"):
        try:
            u="https://query1.finance.yahoo.com/v8/finance/chart/"+symbol+"?range=5d&interval=1d"
            r=json.loads(get(u))["chart"]["result"][0]; q=r["indicators"]["quote"][0]["close"]
            vals=[float(x) for x in q if x is not None]
            stamps=[t for t,c in zip(r["timestamp"],q) if c is not None]
            items.append({"symbol":symbol,"kind":"equity","close":vals[-1],"previous_close":vals[-2] if len(vals)>1 else None,"as_of":datetime.fromtimestamp(stamps[-1],timezone.utc).isoformat(),"source":"Yahoo Finance"})
        except Exception as e: errors.append({"symbol":symbol,"error":str(e)[:180]})
    for symbol in ("BTCUSDT","ETHUSDT"):
        try:
            r=json.loads(get("https://api.binance.com/api/v3/ticker/24hr?symbol="+symbol))
            items.append({"symbol":symbol,"kind":"crypto","price":float(r["lastPrice"]),"change_24h_pct":float(r["priceChangePercent"]),"source":"Binance public API"})
        except Exception as e: errors.append({"symbol":symbol,"error":str(e)[:180]})
    return {"items":items,"errors":errors}

def model_call(name,key_env,model_env,default_model,endpoint,headers_fn,body_fn,extract_fn,prompt):
    key=os.getenv(key_env)
    if not key: return {"provider":name,"status":"not_configured","detail":"请在 GitHub Actions Secrets 配置对应 API Key。"}
    model=os.getenv(model_env) or default_model
    try:
        body=body_fn(model,prompt)
        req=urllib.request.Request(endpoint(model,key),data=json.dumps(body).encode(),headers={"User-Agent":UA,"Content-Type":"application/json",**headers_fn(key)})
        with urllib.request.urlopen(req,timeout=60) as r: raw=json.loads(r.read().decode())
        return {"provider":name,"model":model,"status":"ok","analysis":extract_fn(raw)[:9000]}
    except Exception as e: return {"provider":name,"model":model,"status":"error","detail":str(e)[:300]}

def openai_endpoint(model,key): return "https://api.openai.com/v1/responses"
def openai_headers(key): return {"Authorization":"Bearer "+key}
def openai_body(model,prompt): return {"model":model,"input":prompt,"max_output_tokens":900}
def openai_extract(x):
    if x.get("output_text"): return x["output_text"]
    return "\n".join(c.get("text","") for o in x.get("output",[]) for c in o.get("content",[]) if c.get("type")=="output_text")

def gemini_endpoint(model,key): return "https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent?key="+urllib.parse.quote(key)
def gemini_headers(key): return {}
def gemini_body(model,prompt): return {"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"maxOutputTokens":900}}
def gemini_extract(x): return "\n".join(p.get("text","") for c in x.get("candidates",[]) for p in c.get("content",{}).get("parts",[]))

def claude_endpoint(model,key): return "https://api.anthropic.com/v1/messages"
def claude_headers(key): return {"x-api-key":key,"anthropic-version":"2023-06-01"}
def claude_body(model,prompt): return {"model":model,"max_tokens":900,"messages":[{"role":"user","content":prompt}]}
def claude_extract(x): return "\n".join(c.get("text","") for c in x.get("content",[]) if c.get("type")=="text")

def main():
    DATA.mkdir(exist_ok=True); REPORTS.mkdir(exist_ok=True)
    generated=datetime.now(timezone.utc).isoformat()
    trends=product_trends(); markets=market_snapshot()
    context={"generated_at_utc":generated,"product_trends":trends,"markets":markets}
    prompt=("请用中文作为谨慎的市场研究员分析以下公开数据：分别总结商品搜索趋势线索、股票与加密资产数据、数据缺口、下一步人工核验问题。"
            "明确搜索热度不等于销量；不编造数据或来源；不提供个性化买卖指令，不执行交易。数据：\n"+json.dumps(context,ensure_ascii=False)[:18000])
    models=[
      model_call("OpenAI","OPENAI_API_KEY","OPENAI_MODEL","gpt-4.1-mini",openai_endpoint,openai_headers,openai_body,openai_extract,prompt),
      model_call("Google Gemini","GEMINI_API_KEY","GEMINI_MODEL","gemini-2.5-flash",gemini_endpoint,gemini_headers,gemini_body,gemini_extract,prompt),
      model_call("Anthropic Claude","ANTHROPIC_API_KEY","ANTHROPIC_MODEL","claude-3-5-haiku-latest",claude_endpoint,claude_headers,claude_body,claude_extract,prompt)]
    payload={**context,"ai_models":models,"safety":"仅供研究；不构成投资建议；无自动交易、采购或商品发布功能。"}
    (DATA/"workbench-latest.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    lines=["# AI 工作台｜每日情报","",f"- 生成时间：{generated}","","> 搜索热度不是销量；行情可能延迟。仅供研究，不构成投资建议。本系统不会自动交易、采购或发布商品。","","## 全球商品趋势线索",""]
    lines += [f"- **{x['market']}**：{x['query']}（{x['source']}）" for x in trends["items"]] or ["- 本次未能获取趋势 RSS 数据。"]
    lines += ["",trends["caveat"],"","## 股票与加密货币快照",""]
    for x in markets["items"]:
        if x["kind"]=="equity": lines.append(f"- **{x['symbol']}**：日线值 {x['close']}；前收 {x.get('previous_close')}；时间 {x.get('as_of')}。")
        else: lines.append(f"- **{x['symbol']}**：{x['price']}；24小时涨跌 {x['change_24h_pct']}%。")
    if markets["errors"]: lines += ["","数据异常："]+[f"- {x['symbol']}：{x['error']}" for x in markets["errors"]]
    lines += ["","## 多模型分析",""]
    for x in models: lines += [f"### {x['provider']} — {x['status']}",x.get("analysis") or x.get("detail","未返回分析"),""]
    lines += ["## 使用限制","","- 未配置 API Key 的模型显示 not_configured。","- 不连接交易账户或电商卖家账户，不会下单、采购或发布商品。","- 商品候选需人工核验成本、物流、合规、知识产权和平台规则。",""]
    (REPORTS/"workbench-latest.md").write_text("\n".join(lines),encoding="utf-8")
    print("AI workbench generated; trends=%s markets=%s models_ready=%s"%(len(trends["items"]),len(markets["items"]),sum(x["status"]=="ok" for x in models)))
if __name__=="__main__": main()
