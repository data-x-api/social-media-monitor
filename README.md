# 同行早报 social-media-monitor：每天看小红书、抖音、公众号有什么变化

盯关键词、盯账号、盯某几条作品涨了多少。每天跑一次，告诉你谁发了新的、哪条涨得快、谁改了标题，存成日报和 Excel 能打开的表，也能推到飞书、企业微信、钉钉。

一个 Python 文件，不用装别的包。历史存在你自己的电脑上。数据来自 [DataXAPI](https://dataxapi.com/zh/?ref=gh-social-media-monitor)，按次付费，失败不收费，不用平台账号、Cookie 或扫码。

[免费拿 Key：试用最多 333 次，不用绑卡](https://dataxapi.com/zh/signin/?button=gh-social-media-monitor) · [小红书](docs/xiaohongshu.md) · [抖音](docs/douyin.md) · [公众号](docs/wechat.md) · [English](#english)

## 早上看到的是这样

2026-12-24 真跑的一次，节选：新发 37 条只留了 4 条，去掉了链接和普通用户的昵称。这是当天第三次跑，所以离上一次只有 13 分钟；每天跑一次，写的就是“24 小时里”。

```text
同行早报 12-24 08:47

先看：小红书 · 关键词「霸王茶姬」 有新的《感觉另一个更好看，又没得到！》（赞 1 评 16 转 1）、《霸王茶姬联名史努比谁抢到了》（赞 1 评 10 转 2）、《买到了！霸王茶姬史努比联名实物……》（赞 4 评 1 转 3）。
一共新发 37 条。账号都查全了，关键词看完了搜索给的新内容，作品都查到了。

这次花了 $0.204。本月 $0.696，上限 $3。

小红书 · 关键词「霸王茶姬」
新发
- 12-24 08:37 买到了！霸王茶姬史努比联名实物……｜赞 4 评 1 藏 0 转 3
- 12-24 08:32 霸王茶姬联名史努比谁抢到了｜赞 1 评 10 藏 0 转 2
- 12-24 08:27 感觉另一个更好看，又没得到！｜赞 1 评 16 藏 0 转 1

公众号 · 关键词「霸王茶姬」
新发
- 12-24 08:22 2026绝美周边｜霸王茶姬杯贴自定义分享合集（附教程）

抖音 · 作品「叮！heytea lab的圣诞惊喜🔔」
盯着的作品
- 叮！heytea lab的圣诞惊喜🔔｜13 分钟里 赞 3108 → 3111，藏 52 → 53，转 250 → 253

公众号 · 作品「霸王茶姬 x PEANUTS｜和史努比一起接住冬日苹果暖意」
盯着的作品
- 霸王茶姬 x PEANUTS｜和史努比一起接住冬日苹果暖意｜13 分钟里 藏 0 → 1，转 4 → 5，阅读 126 → 153

查了哪些
- 小红书 · 关键词「霸王茶姬」：看了 60 条，接上了上次（12-24 08:06）
- 小红书 · 关键词「露营咖啡」：看了 20 条，接上了上次（12-24 08:07），没有变化
- 小红书 · 账号「喜茶」：看了 20 条，查全了，没有变化。盯的是：【有认证】｜小红书号 49328615499
- 公众号 · 账号「heytea喜茶」：看了 24 条，查全了，没有变化。盯的是：编号 gh_534d013c777c
```

推到飞书群里是这样，同一次运行，节选，去掉了普通用户的昵称：

<img src="docs/feishu-card.png" width="480" alt="飞书群里的同行早报：小红书、抖音、公众号的新内容，和盯着的作品涨了多少">

这次都查完了。有没查完的，会单独列出来，写成“翻满 3 页，还没接上上次（12-23 08:07），只连着看到 12-23 21:40，要接上大约得翻 8 页”这样。

## 三步跑起来

**1. 把这句话发给你电脑上的 AI**（Claude Code、Codex、WorkBuddy 都行），方括号里换成你的：

> 把 https://github.com/data-x-api/social-media-monitor 下载到我的用户目录，读它的 README，帮我写好 watchlist.txt：小红书盯关键词［露营咖啡］，抖音盯账号［主页链接］，公众号盯［它任意一篇文章的链接］。写好先运行 `python3 monitor.py plan`，告诉我最多花多少，我同意了再运行 `python3 monitor.py run`。它要跑几分钟，查完一个打印一行；命令被掐断就马上原样再跑一次，会接着查，别加 `--again`。跑完把日报里“这次认下的账号”念给我核对。

**2. 填 Key，定上限。** [拿一把 Key](https://dataxapi.com/zh/signin/?button=gh-social-media-monitor)，自己填进 `.env` 里 `DATAXAPI_API_KEY=` 后面，不用发给 AI。上限写在 `watchlist.txt` 的 `每次最多花`、`每月最多花`，单位美元。

**3. 跑一次。** 第一次每个对象只看一页，把现有内容记成起点，不当成新发，同时告诉你花了多少。日报最前面写着认下的是哪几个账号，看一眼认没认错。第二次开始报变化。

自己动手也是三步，Python 3.9 以上（Windows 把 `python3` 换成 `py`，`cp` 换成 `copy`）：

```bash
git clone https://github.com/data-x-api/social-media-monitor && cd social-media-monitor
cp examples/xiaohongshu.txt watchlist.txt && cp .env.example .env   # 改名单，填 Key
python3 monitor.py plan                                             # 最多花多少，不花钱
python3 monitor.py run                                              # 跑一次
```

## 名单怎么写

一个 `watchlist.txt`，几个平台可以写在一起。每个平台有一份能直接改的示例：[小红书](examples/xiaohongshu.txt)、[抖音](examples/douyin.txt)、[公众号](examples/wechat.txt)。

```text
[设置]
每次最多花 = 0.5
每月最多花 = 10
重点词 = 降价, 新品

[小红书 关键词]
露营咖啡

[抖音 账号]
https://www.douyin.com/user/…

[公众号 账号]
某某咖啡 [重点]

[抖音 作品]
8.97 复制打开抖音，看看… https://v.douyin.com/…
```

- 方括号里是“平台 盯法”。盯法三种：关键词、账号、作品。
- 盯账号最稳妥的是贴主页链接或整段分享文案（公众号贴它任意一篇文章的链接）。也可以写名字：搜到的第一个就叫这个名字，而且没有别的同名号，或者同名里只有它有认证，才自动认下；其他情况在日报里列出候选，写明有没有认证、主体、简介、粉丝，挑一行整行贴回名单。
- 行尾加 `[重点]`，它的新内容排在日报最前面；公众号另补一次阅读数，小红书账号另补笔记链接。

| 设置 | 默认 | 意思 |
|---|---:|---|
| `每次最多花` | 0.5 | 跑一次最多花多少美元，到了就停并写明 |
| `每月最多花` | 10 | 一个月最多花多少美元 |
| `关键词最多翻几页` | 3 | 接上上次就停，用不完。热门词一天新发很多，接不上时日报会写大约要翻几页（抖音查两遍，多给一页） |
| `账号最多翻几页` | 10 | 停了很多天没跑，要补的多，就会往后翻 |
| `涨得快至少涨`、`涨得快至少涨百分之` | 100、50 | 两次之间，某个数至少多了 100，而且至少多了 50%，才算涨得快 |
| `重点词` | 空 | 标题或正文里有这些词的新内容，进日报开头的“先看”。一共挑 3 条：标了 `[重点]` 的在前，其余赞、评、藏、转加起来多的在前 |
| `几小时内不重查` | 6 | 刚查完的不再查，手滑多跑一次不多花 |
| `公众号阅读数等几小时` | 24 | 重点文章发出多久后补阅读数 |

## 什么算新，什么算查全

- 每次运行，每个关键词和账号都从最新一条往回看，不从上次停下的那页接着翻。6 小时内刚查完的不重查，会写明。
- **新发**：以前没见过，而且发布时间晚于上次查完这个对象的时间。置顶也照这个判。
- **补录**：上次查完之前发的，这次才第一次看到。单独列，不混进新发。你开始盯之前就有的老内容，看到了只记下来，不报。平台没给发布时间的单独列。
- **账号查全了**：从新到旧，翻到上次查完的时间再往前一天。
- **关键词接上了上次**：搜索按最新排，翻到上次查完的时间再往前两小时。没接上之前搜索就给完了，写“搜索给的 15 条都看了”。
- **没查完**：翻满页数还没接上、断了、平台没给全，都写成“没查完”，不会写成“没有更新”。翻满的写明连着看到了哪一刻、大约要翻几页才够。下次还是补到上次查完的时间为止，报过的不重复报。
- **涨了多少**：两次有数的记录相减，写明隔了多久。平台没给的数留空，不当成 0。
- 小红书、抖音的搜索每次给的不完全一样，前后脚搜两次也会差几条。想看得更全，把同一个词换个说法再写一行，比如有了“霸王茶姬”，再加一行“霸王茶姬 联名”，多一行就多算一个关键词的钱。
- 搜索结果不等于平台上的全部内容。一条内容从搜索里消失，不代表它被删了。

停几天再跑，会把中间的补上。关键词只能看近一周，停了超过 7 天会写明哪段没覆盖。

## 每天自动跑

先手动跑通一次，再选一句。电脑关着或睡着那天会错过，下次跑会补上。

**Mac、Linux**（在终端里粘贴，每天 8:07）：

```bash
(crontab -l 2>/dev/null; echo "7 8 * * * cd '$PWD' && '$(command -v python3)' monitor.py run >> data/run.log 2>&1") | crontab -
```

在 `social-media-monitor` 文件夹里运行。Mac 上别把文件夹放在“桌面”“文稿”“下载”里，系统会拦住定时任务读这几个地方。

**Windows**（在命令提示符里粘贴；文件夹放在用户目录下）：

```bat
schtasks /Create /TN social-media-monitor /SC DAILY /ST 08:07 /TR "cmd /c cd /d %USERPROFILE%\social-media-monitor && py monitor.py run >> data\run.log 2>&1"
```

**AI 助手**（能定时的，比如 WorkBuddy、Codex）：

> 每天早上 8 点，在 social-media-monitor 文件夹运行一次 `python3 monitor.py run`，把打印出来的日报给我看。它要跑几分钟，被掐断就马上原样再跑一次，会接着查。没查完的原样告诉我，不要自己加 `--again` 重跑。

## 推到群里

在群里加一个自定义机器人，把地址填进 `.env`。填了哪个就推哪个，都不填就只存本地。

| 群 | 填哪个 | 机器人的安全设置 |
|---|---|---|
| 飞书 | `FEISHU_WEBHOOK` | 选“签名校验”就把密钥填进 `FEISHU_SECRET`；选“关键词”就填“同行早报” |
| 企业微信 | `WECOM_WEBHOOK` | 不用设 |
| 钉钉 | `DINGTALK_WEBHOOK` | 选“加签”就把密钥填进 `DINGTALK_SECRET`；选“关键词”就填“同行早报” |

日报先存本地再推。群里每一类先列最热的 8 条，放不下就少列几条，写明“还有几条，在本地日报里”，一个热词不会把后面的挤掉。没推成功，下次运行先补推，不重新取数；想马上补推：`python3 monitor.py push`。

## 花多少钱

价格每次运行时从[线上目录](https://dataxapi.com/zh/pricing/?ref=gh-social-media-monitor)读。按 2026-12-24 的目录价，每天跑一次、一个月 30 天：

| 盯什么 | 每天 | 一个月 |
|---|---:|---:|
| 1 个小红书或公众号关键词，1 页到 3 页 | $0.02 到 $0.06 | $0.6 到 $1.8 |
| 1 个抖音关键词，两遍共 2 页到 4 页 | $0.04 到 $0.08 | $1.2 到 $2.4 |
| 1 个小红书博主或公众号，1 页 | $0.02 | $0.6 |
| 1 个抖音账号，1 页 | $0.002 | $0.06 |
| 1 条抖音视频的播放和赞 | $0.002 | $0.06 |
| 1 篇小红书笔记或公众号文章的数字 | $0.02 | $0.6 |

- 第一次每个对象只看 1 页；用名字或短链接的，另加一次换编号的钱，跟查 1 页一样。
- 关键词要翻几页看它有多热。按 2026-12-24 小红书的真实结果算：“露营咖啡”翻 2 页就接上前一天；一个大品牌的名字翻 3 页只看回约 8 小时，想天天接上要翻 11 页左右，一天约 $0.22。
- 要多久：2026-12-24 真跑一次，12 行名单、14 次请求，同时查 4 个，用了 81 秒。
- `python3 monitor.py plan` 先告诉你这次最多花多少，不花钱。
- 断线、关机、重跑，用同一个请求编号取回结果，同一次请求不会扣两次。断了半小时以内再跑，接着上次断的那一页；更久就从最新一条重新看，这几页另算钱。
- 刚查完的 6 小时内不再查。一定要再查，加 `--again`。
- 报错不收费。每次花了多少，日报里写着。

## 文件都在哪

| 文件 | 是什么 |
|---|---|
| `watchlist.txt`、`.env` | 你的名单、Key 和群机器人地址，不会被提交到 Git |
| `data/reports/日期_时间.md`、`.csv` | 日报，和这次看到的每一条（Excel 直接双击打开） |
| `data/monitor.db` | 历史记录（SQLite）。换电脑时把整个 `data/` 拷过去 |

## 加一个平台

在 `monitor.py` 开头的 `PLATFORMS` 里照样子加一段：搜索、账号作品、作品详情各用哪个接口，编号长什么样。别的不用动。接口见[全部接口](https://dataxapi.com/zh/apis/?ref=gh-social-media-monitor)。

互不相关的对象最多同时查 4 个，你的账户许可的更少就按账户的来。

改完跑测试：`python3 test_monitor.py`。全在本机，不连外网、不花钱，一分钟以内。测试会把一次运行的每一步都断一遍再重跑，还会随机出 3,000 轮故障，核对扣费、进度和日报对得上。

## English

**social-media-monitor** tells you each morning what changed at the accounts, keywords and posts you follow on Xiaohongshu (RedNote), Douyin and WeChat Official Accounts: what is new, what is growing fast (from what to what, over how long), whose title changed, and what could not be checked in full and why.

One Python file, 3.9+, standard library only. History stays in a local SQLite file. Each run writes a Markdown report and a CSV, and can post to Feishu, WeCom or DingTalk. Reports are in Chinese. Data comes from [DataXAPI](https://dataxapi.com/?ref=gh-social-media-monitor): pay per call, failed calls are not charged, no platform account or cookie needed.

```bash
git clone https://github.com/data-x-api/social-media-monitor && cd social-media-monitor
cp examples/xiaohongshu.txt watchlist.txt && cp .env.example .env   # edit the list, add your key
python3 monitor.py plan    # the most this run can cost, free
python3 monitor.py run     # check once; the first run is the starting point
```

- **Get a key**: [free trial, up to 333 calls, no card](https://dataxapi.com/signin/?button=gh-social-media-monitor). Put it in `.env` as `DATAXAPI_API_KEY`.
- **The list**: `[小红书 关键词]`, `[抖音 账号]`, `[公众号 作品]` and so on: platform, then keyword (关键词), account (账号) or post (作品). Under each, one per line: a word, a profile or post link, a whole share text, or an account's name.
- **New** means not seen before and published after the last finished check. Posts from before that, seen for the first time, are listed apart; posts older than your first run are only noted.
- **Account names**: a profile link is the surest. A name is taken only when the first result has exactly that name and is the only one, or the only verified one; otherwise the report lists the candidates to choose from.
- **Keywords** are read newest first until the last check is reached. If the page cap comes first, the report says how far back it got and about how many pages it would take.
- **It takes a few minutes** and prints a line per item. If the command is cut off, run it again as it was: it picks up where it stopped.
- **Spending**: a cap per run (`每次最多花`) and per month (`每月最多花`), in US dollars. The request ID is saved before each paid call, so a dropped connection or a killed run fetches the same result again and is not charged twice.
- **Every day**: run it from cron, Task Scheduler or your AI assistant. A missed day is made up on the next run.
- **Tests**: `python3 test_monitor.py`, offline, under a minute.

## License

MIT
