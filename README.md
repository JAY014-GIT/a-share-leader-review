# A股龙头战法自动复盘系统

这是一套可以部署到 GitHub Pages 的个人版自动复盘系统：

- 每个交易日自动采集涨停池、跌停池、炸板池、指数、市场宽度和板块排行
- 自动生成连板梯队、板块强度、龙头候选、情绪周期和负反馈
- 配置 OpenAI API 后生成结构化“龙头战法深度复盘”
- 未配置 OpenAI API 时仍会生成规则版复盘
- 自动保存每天的 JSON 报告，可按日期回看
- 网页支持本地复盘笔记、历史曲线、龙头评分和次日剧本
- API 密钥只放 GitHub Secrets/环境变量，不会写入网页

> 重要：ChatGPT Plus 和 OpenAI API 是两套独立计费系统。部署 AI 复盘需要单独开通 API 计费。

---

## 一、项目结构

```text
.
├─ .github/workflows/
│  ├─ daily-review.yml       # 每个交易日自动生成报告
│  └─ deploy-pages.yml       # 自动发布 GitHub Pages
├─ docs/
│  ├─ index.html
│  ├─ assets/
│  └─ data/
│     ├─ manifest.json
│     ├─ latest.json
│     └─ reports/
├─ scripts/update_market.py  # 主程序
├─ src/ashare_review/
│  ├─ eastmoney.py           # 东方财富公开行情采集
│  ├─ tushare_provider.py    # Tushare增强数据
│  ├─ rules.py               # 龙头战法规则引擎
│  ├─ ai_report.py           # AI结构化复盘
│  └─ storage.py
└─ tests/
```

---

## 二、最快部署方法

### 1. 创建 GitHub 仓库

在 GitHub 新建一个仓库，例如：

```text
a-share-leader-review
```

把本项目解压后的全部文件上传到仓库根目录。

### 2. 添加密钥

打开：

```text
Repository → Settings → Secrets and variables → Actions
```

添加以下 Repository secrets：

| Secret | 是否必须 | 用途 |
|---|---:|---|
| `OPENAI_API_KEY` | 可选 | 生成AI深度复盘 |
| `TUSHARE_TOKEN` | 可选但推荐 | 获取涨停原因、标签、封单等增强字段 |
| `OPENAI_MODEL` | 可选 | 指定API模型 |

没有任何密钥时，系统仍会使用东方财富公开接口和规则引擎运行。

### 3. 启用 GitHub Pages

打开：

```text
Repository → Settings → Pages
```

将 Source 设置为：

```text
GitHub Actions
```

然后进入 Actions 页面，手动运行一次：

```text
Daily A-share Leader Review
```

执行完成后，`Deploy GitHub Pages` 会自动发布网页。

### 4. 查看网页

Pages 页面会显示访问地址，通常是：

```text
https://你的用户名.github.io/仓库名/
```

---

## 三、自动运行时间

工作流默认在北京时间交易日执行两次：

- 15:35：东方财富收盘数据初版
- 16:20：尝试用 Tushare 增强涨停原因、标签和封单信息

第二次运行会覆盖并增强同一天报告，不会生成重复日期。

GitHub 定时任务可能延迟几分钟；可以在 Actions 页面随时手动执行。

---

## 四、本地运行

### Windows

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python scripts/update_market.py --demo
python -m http.server 8000 -d docs
```

浏览器打开：

```text
http://localhost:8000
```

生成真实当日数据：

```powershell
python scripts/update_market.py
```

指定日期：

```powershell
python scripts/update_market.py --date 2026-07-17
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/update_market.py --demo
python -m http.server 8000 -d docs
```

---

## 五、数据层级

系统按以下优先级获取数据：

1. **Tushare `limit_list_ths`**  
   有权限时获取涨停原因、标签、状态、封单额、换手率等。

2. **东方财富公开涨停池接口**  
   作为无密钥基础数据源，获取涨停、跌停、炸板、连板、封板时间和所属行业。

3. **东方财富全市场行情**  
   统计上涨、平盘、下跌家数、成交额、指数和板块排行。

某个接口失败时，程序会保留警告并使用其余数据继续生成报告，不会用0覆盖历史有效数据。

---

## 六、龙头战法规则

规则引擎会自动计算：

- 全市场涨跌宽度
- 涨停、跌停、炸板和封板率
- 最高板、连板股数量、连板梯队
- 2板、3板及以上结构
- 板块涨停数、连板数、最高高度和封单强度
- 空间龙、板块龙、容量候选和补涨候选
- 一字板风险、开板次数、高位孤立和板块跟随度
- 情绪分与周期状态
- 旧周期负反馈和次日观察条件

AI只负责解释结构化事实，不负责替代数据统计。

---

## 七、AI复盘输出

配置 API 后，系统要求模型输出固定 JSON 结构：

- 市场环境
- 情绪周期和证据
- 主线/支线判断
- 龙头候选分析
- 高位负反馈
- 次日竞价观察
- 开盘确认条件
- 可参与模式
- 回避方向
- 仓位与风险提示

AI调用失败时会自动回退到规则版，网页仍可正常更新。

---

## 八、常见问题

### 网页显示“示例模式”

直接双击 `index.html` 时，浏览器通常不允许读取本地 JSON。项目会显示内置示例。

使用：

```text
python -m http.server 8000 -d docs
```

或部署到 GitHub Pages 后即可读取每天的真实报告。

### 为什么没有精确题材原因？

无 Tushare 权限时，公开涨停池通常只能稳定获取所属行业等字段。添加有权限的 `TUSHARE_TOKEN` 后，可以增强“涨停原因、标签、封单额”等分析。

### ChatGPT Plus 能直接用吗？

不能。ChatGPT订阅与API单独计费，需要在OpenAI API平台开通计费并创建API密钥。

### API密钥可以写进网页吗？

不可以。密钥必须放在 `.env`、GitHub Secrets 或服务器环境变量中。网页只读取已经生成的JSON报告。

---

## 九、免责声明

本项目只用于数据整理、市场复盘和策略研究，不构成任何投资建议。龙头战法波动和回撤风险较高，规则评分不代表股票未来表现。
