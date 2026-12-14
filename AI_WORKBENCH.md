# AI 工作台（MVP）

整合三个任务：
1. GitHub Actions 定时采集公开商品趋势与市场行情。
2. 通过 API 可选调用 OpenAI、Gemini、Claude 三种模型。
3. 提供手机友好的只读仪表盘。

## 自动运行
工作流：.github/workflows/ai-workbench.yml
默认每天 01:15 UTC 自动运行；也可在仓库 Actions 页面手动运行。

## 配置模型 API
在 GitHub 仓库 Settings → Secrets and variables → Actions → New repository secret 中按需添加：
- OPENAI_API_KEY
- GEMINI_API_KEY
- ANTHROPIC_API_KEY

可选模型变量：
- OPENAI_MODEL（默认 gpt-4.1-mini）
- GEMINI_MODEL（默认 gemini-2.5-flash）
- ANTHROPIC_MODEL（默认 claude-3-5-haiku-latest）

没有配置密钥时，公开数据采集和报告仍可运行；模型显示 not_configured。密钥只通过 GitHub Secrets 注入运行环境，禁止提交到代码、报告或聊天。

## 文件
- scripts/ai_workbench.py：数据采集、模型 API 调用和报告生成。
- data/workbench-latest.json：结构化最新结果。
- reports/workbench-latest.md：完整文字报告。
- ai-workbench/index.html：静态仪表盘。

仪表盘需部署到 GitHub Pages 或其他静态网站服务；直接打开 HTML 文件可能因浏览器本地文件限制而无法读取 JSON。

## 数据边界
Google Trends RSS 是搜索趋势线索，不代表销量、转化率或利润。行情来自 Yahoo Finance 与 Binance 公共接口，可能延迟或不可用。模型只分析已采集的数据，不会凭空补齐缺失值。

本 MVP 不连接交易账户或电商卖家账户，不会下单、采购、自动发布商品或执行真实交易。投资相关内容仅供研究，不构成投资建议。
