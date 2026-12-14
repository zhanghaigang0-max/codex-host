#!/usr/bin/env python3
"""Reusable model API helpers are imported from the existing AI workbench."""
import json
from datetime import datetime, timezone
from pathlib import Path
from ai_workbench import get, model_call, openai_endpoint, openai_headers, openai_body, openai_extract, gemini_endpoint, gemini_headers, gemini_body, gemini_extract, claude_endpoint, claude_headers, claude_body, claude_extract
ROOT=Path(__file__).resolve().parents[1]
def run_models(context, prompt):
    return [
      model_call("OpenAI","OPENAI_API_KEY","OPENAI_MODEL","gpt-4.1-mini",openai_endpoint,openai_headers,openai_body,openai_extract,prompt),
      model_call("Google Gemini","GEMINI_API_KEY","GEMINI_MODEL","gemini-2.5-flash",gemini_endpoint,gemini_headers,gemini_body,gemini_extract,prompt),
      model_call("Anthropic Claude","ANTHROPIC_API_KEY","ANTHROPIC_MODEL","claude-3-5-haiku-latest",claude_endpoint,claude_headers,claude_body,claude_extract,prompt)]
def save_report(folder, title, context, models, scope, source_note):
    data=ROOT/"data"/folder; reports=ROOT/"reports"/folder
    data.mkdir(parents=True,exist_ok=True); reports.mkdir(parents=True,exist_ok=True)
    payload={**context,"ai_models":models,"disclaimer":"仅供研究，不构成投资建议；不连接券商或交易所，不执行真实交易。"}
    (data/"latest.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    lines=[f"# {title}","",f"- 生成时间 UTC：{context['generated_at_utc']}",f"- 分析范围：{scope}",f"- 数据源：{source_note}","- 行情可能延迟或不可用；仅供研究，不构成投资建议，不执行交易。","","## 数据快照",""]
    for item in context["assets"]: lines.append("- "+json.dumps(item,ensure_ascii=False))
    if context.get("errors"): lines += ["","## 数据异常"]+[f"- {e}" for e in context["errors"]]
    lines += ["","## 多模型独立分析",""]
    for m in models: lines += [f"### {m['provider']}（{m['status']}）",m.get("analysis") or m.get("detail","无结果"),""]
    (reports/"latest.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
