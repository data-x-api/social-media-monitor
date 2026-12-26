# 同行早报 social-media-monitor：每天看同行在 11 个平台上有什么变化

**[English guide](#english): watch competitors on TikTok, Instagram, YouTube and X, with reports in English posted to Slack or Discord.**

盯关键词、盯账号、盯某几条作品涨了多少：小红书、抖音、公众号、视频号、B 站、快手、微博、TikTok、Instagram、YouTube、X。每天跑一次，告诉你谁发了新的、哪条涨得快、谁改了标题，存成日报和 Excel 能打开的表，也能推到飞书、企业微信、钉钉、Slack、Discord。

一个 Python 文件，不用装别的包。历史存在你自己的电脑上。数据来自 [DataXAPI](https://dataxapi.com/zh/?ref=gh-social-media-monitor)，按次付费，失败不收费，不用平台账号、Cookie 或扫码。

[免费拿 Key：试用最多 333 次，不用绑卡](https://dataxapi.com/zh/signin/?button=gh-social-media-monitor)

## 每个平台能盯什么

| 平台 | 关键词 | 账号 | 单条作品 | 说明 | 示例名单 |
|---|:-:|:-:|:-:|---|---|
| 小红书 | ✓ | ✓ | ✓ | [怎么盯](docs/xiaohongshu.md) | [xiaohongshu.txt](examples/xiaohongshu.txt) |
| 抖音 | ✓ | ✓ | ✓ | [怎么盯](docs/douyin.md) | [douyin.txt](examples/douyin.txt) |
| 公众号 | ✓ | ✓ | ✓ | [怎么盯](docs/wechat.md) | [wechat.txt](examples/wechat.txt) |
| 视频号 | ✓ | ✓ | ✓ | [怎么盯](docs/wechat-channels.md) | [wechat-channels.txt](examples/wechat-channels.txt) |
| B 站 | ✓ | ✓ | ✓ | [怎么盯](docs/bilibili.md) | [bilibili.txt](examples/bilibili.txt) |
| 快手 | | ✓ | ✓ | [怎么盯](docs/kuaishou.md) | [kuaishou.txt](examples/kuaishou.txt) |
| 微博 | ✓ | ✓ | ✓ | [怎么盯](docs/weibo.md) | [weibo.txt](examples/weibo.txt) |
| TikTok | ✓ | ✓ | ✓ | [How](docs/tiktok.md) | [tiktok.txt](examples/tiktok.txt) |
| Instagram | | ✓ | ✓ | [How](docs/instagram.md) | [instagram.txt](examples/instagram.txt) |
| YouTube | | ✓ | ✓ | [How](docs/youtube.md) | [youtube.txt](examples/youtube.txt) |
| X | ✓ | ✓ | ✓ | [How](docs/x.md) | [x.txt](examples/x.txt) |

快手、Instagram、YouTube 的搜索不按发布时间排，分不出哪条是新发的，所以盯账号和作品，不盯关键词。

## 公众号名单只取新文章

做简报只要新文章的标题、时间和链接，可以单独建一个 `news.txt`。用原始编号、公众号全名或它发过的文章链接，一行一个。

```text
[设置]
每次最多花 = 0.20
每月最多花 = 3
账号最多翻几页 = 5
[公众号 账号]
gh_240fbf8b33e4 36氪
gh_44e9b2141610 晚点LatePost
```

设好 `DATAXAPI_API_KEY`，把日期改成你要的第一天（北京时间，含当天）。

```bash
python3 monitor.py only-new --list news.txt --since 2026-12-20        # 先看最高花费
python3 monitor.py only-new --list news.txt --since 2026-12-20 --yes  # 确认再取
```

**这次只是定起点，下次才报新增。** 第一张 CSV 给你指定日期以来的历史文章。下次照抄程序打印的命令，保留原日期和名单路径。每个号都从第一页往回找上次对齐的第一篇，按文章编号去重，只把新增写进 `data/only-new/news.txt/reports/` 下的一张新 CSV。后来加进名单的号也会先取历史。

上次首篇没看到，翻到一篇发得更早、之前交过的文章也算接上，并单独提示哪篇可能已删除。单价按运行时的目录算，每次读列表都按页计费，没有新增也要读首页。要限制花费，请在名单里写好上限。

结尾会报新增篇数、没对齐的号数、实扣和本次上限。没对齐时退出码为 1，已拿到的先交，那个号的起点不前移。怎么补见[公众号说明](docs/wechat.md)。这条命令不推群，不查阅读数。进度和月限按名单文件各自记录，与原来的日报分开。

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

<img src="https://raw.githubusercontent.com/data-x-api/social-media-monitor/main/docs/feishu-card.png" width="480" alt="飞书群里的同行早报：小红书、抖音、公众号的新内容，和盯着的作品涨了多少">

这次都查完了。有没查完的，会单独列出来，写成“翻满 3 页，还没接上上次（12-23 08:07），只连着看到 12-23 21:40，要接上大约得翻 8 页”这样。

## 三步跑起来

**1. 把这句话发给你电脑上的 AI**（Claude Code、Codex、WorkBuddy 都行），方括号里换成你的：

> 把 https://github.com/data-x-api/social-media-monitor 下载到我的用户目录，读它的 README，帮我写好 watchlist.txt：小红书盯关键词［露营咖啡］，抖音盯账号［主页链接］，公众号盯［它任意一篇文章的链接］。写好先运行 `python3 monitor.py plan`，告诉我最多花多少，我同意了再运行 `python3 monitor.py run`。它要跑几分钟，查完一个打印一行；命令被掐断就马上原样再跑一次，会接着查，别加 `--again`。跑完把日报里“这次认下的账号”念给我核对。

**2. 填 Key，定上限。** [拿一把 Key](https://dataxapi.com/zh/signin/?button=gh-social-media-monitor)，自己填进 `.env` 里 `DATAXAPI_API_KEY=` 后面，不用发给 AI。用 `npx dataxapi login` 登录过的不用填。Key 只发给 `https://api.dataxapi.com`。上限写在 `watchlist.txt` 的 `每次最多花`、`每月最多花`，单位美元。

**3. 跑一次。** 第一次每个对象只看一页，把现有内容记成起点，不当成新发，同时告诉你花了多少。日报最前面写着认下的是哪几个账号，看一眼认没认错。第二次开始报变化。

自己动手也是三步，Python 3.9 以上（Windows 把 `python3` 换成 `py`，`cp` 换成 `copy`）：

```bash
git clone https://github.com/data-x-api/social-media-monitor && cd social-media-monitor
cp examples/xiaohongshu.txt watchlist.txt && cp .env.example .env   # 改名单，填 Key
python3 monitor.py plan                                             # 最多花多少，不花钱
python3 monitor.py run                                              # 跑一次
```

不想下载代码，装了 [uv](https://docs.astral.sh/uv/) 的可以直接用命令，名单、`.env` 和 `data/` 都放在当前文件夹：

```bash
uvx social-media-monitor plan      # 最多花多少，不花钱
uvx social-media-monitor run       # 跑一次；也可以 pipx install social-media-monitor
```

## 名单怎么写

一个 `watchlist.txt`，几个平台可以写在一起。每个平台有一份能直接改的示例，在[上面那张表](#每个平台能盯什么)里。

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

- 方括号里是“平台 盯法”。盯法三种：关键词、账号、作品。平台写：小红书、抖音、公众号、视频号、B站、快手、微博、TikTok、Instagram、YouTube、X。
- TikTok、Instagram、YouTube、X 的账号写 `@账号名` 或主页链接。
- 名单第一个方括号用中文写，日报就是中文；用英文写，日报就是英文。中途换语言，历史照样接得上。
- 盯账号最稳妥的是贴主页链接或整段分享文案（公众号贴它任意一篇文章的链接）。也可以写名字：搜到的第一个就叫这个名字，而且没有别的同名号，或者同名里只有它有认证，才自动认下；其他情况在日报里列出候选，写明有没有认证、主体、简介、粉丝，挑一行整行贴回名单。
- 行尾加 `[重点]`，它的新内容排在日报最前面；公众号另补一次阅读数，小红书账号另补笔记链接。

| 设置 | 默认 | 意思 |
|---|---:|---|
| `每次最多花` | 0.5 | 跑一次最多花多少美元，到了就停并写明 |
| `每月最多花` | 10 | 一个月最多花多少美元 |
| `关键词最多翻几页` | 3 | 接上上次就停，用不完。热门词一天新发很多，接不上时日报会写大约要翻几页（抖音、TikTok 查两遍，多给一页）。想只给一个平台调大，前面写上平台名：`微博 关键词最多翻几页 = 50` |
| `账号最多翻几页` | 10 | 停了很多天没跑，要补的多，就会往后翻 |
| `涨得快至少涨`、`涨得快至少涨百分之` | 100、50 | 两次之间，某个数至少多了 100，而且至少多了 50%，才算涨得快。播放要多 100 倍才算，也就是 1 万次 |
| `重点词` | 空 | 标题或正文里有这些词的新内容，进日报开头的“先看”。一共挑 3 条：标了 `[重点]` 的在前，其余赞、评、藏、转加起来多的在前 |
| `几小时内不重查` | 6 | 刚查完的不再查，手滑多跑一次不多花 |
| `公众号阅读数等几小时` | 24 | 重点文章发出多久后补阅读数 |

## 什么算新，什么算查全

- 每次运行，每个关键词和账号都从最新一条往回看，不从上次停下的那页接着翻。6 小时内刚查完的不重查，会写明。
- **新发**：以前没见过，而且发布时间晚于上次查完这个对象的时间。置顶也照这个判。
- **列表会晚**：X、Instagram 的账号列表有时晚一两个小时。拿到的和上次是同一份，日报会写明，不写成没有变化；还没出现的新帖，下次再报。单独盯的作品每次单查，没有这个问题。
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

在群里加一个自定义机器人，把地址填进 `.env`。填了哪个就推哪个；都不填就只存本地，不往任何地方发。

| 群 | 填哪个 | 机器人的安全设置 |
|---|---|---|
| 飞书 | `FEISHU_WEBHOOK` | 选“签名校验”就把密钥填进 `FEISHU_SECRET`；选“关键词”就填“同行早报” |
| 企业微信 | `WECOM_WEBHOOK` | 不用设 |
| 钉钉 | `DINGTALK_WEBHOOK` | 选“加签”就把密钥填进 `DINGTALK_SECRET`；选“关键词”就填“同行早报” |
| Slack | `SLACK_WEBHOOK` | 不用设 |
| Discord | `DISCORD_WEBHOOK` | 不用设 |

日报先存本地再推。群里每一类先列最热的 8 条，放不下就少列几条，写明“还有几条，在本地日报里”，一个热词不会把后面的挤掉。没推成功，会写明是哪个群、为什么；三天内下次运行先补推，不重新取数；想马上补推：`python3 monitor.py push`，全推成了退出码是 0，有没推成的是 1。

## 花多少钱

替多家客户做报告？[用三家客户试一次分账](examples/multi-client/README.md)。一条命令离线跑完限额、换 Key 和月末导表。接入自己的程序后，每家客户一把 Key，按实扣金额算账。

价格每次运行时从[线上目录](https://dataxapi.com/zh/pricing/?ref=gh-social-media-monitor)读。按 2026-12-24 的目录价，每天跑一次、一个月 30 天：

| 盯什么 | 每天 | 一个月 |
|---|---:|---:|
| 1 个小红书或公众号关键词，1 页到 3 页 | $0.02 到 $0.06 | $0.6 到 $1.8 |
| 1 个抖音关键词，两遍共 2 页到 4 页 | $0.04 到 $0.08 | $1.2 到 $2.4 |
| 1 个小红书博主或公众号，1 页 | $0.02 | $0.6 |
| 1 个视频号关键词，1 页到 3 页 | $0.02 到 $0.06 | $0.6 到 $1.8 |
| 1 个视频号或快手账号，1 页 | $0.02 | $0.6 |
| 1 个 B 站、微博或 X 关键词，1 页到 3 页 | $0.002 到 $0.006 | $0.06 到 $0.18 |
| 1 个 TikTok 关键词，两遍共 2 页到 4 页 | $0.004 到 $0.008 | $0.12 到 $0.24 |
| 1 个 B 站、微博、TikTok 或 X 账号，1 页 | $0.002 | $0.06 |
| 1 个 Instagram 账号，2 页 | $0.004 | $0.12 |
| 1 个 YouTube 频道，视频和 Shorts 各 1 页 | $0.004 | $0.12 |
| 1 个抖音账号，1 页 | $0.002 | $0.06 |
| 1 条抖音视频的播放和赞 | $0.002 | $0.06 |
| 1 篇小红书笔记或公众号文章的数字 | $0.02 | $0.6 |

- 第一次每个对象只看 1 页；用名字或短链接的，另加一次换编号的钱，跟查 1 页一样。
- 关键词要翻几页看它有多热。按 2026-12-24 小红书的真实结果算：“露营咖啡”翻 2 页就接上前一天；一个大品牌的名字翻 3 页只看回约 8 小时，想天天接上要翻 11 页左右，一天约 $0.22。
- 要多久：2026-12-24 上面那份日报，11 个对象、12 次请求，同时查 4 个，用了 66 秒。
- `python3 monitor.py plan` 先告诉你这次最多花多少，不花钱。没先看就直接 `run` 的，头一次也会先打印这份报价再开始；以后定时跑不再打印。
- 断线、关机、重跑，用同一个请求编号取回结果，同一次请求不会扣两次。断了半小时以内再跑，接着上次断的那一页；更久就从最新一条重新看，这几页另算钱。
- 刚查完的 6 小时内不再查。一定要再查，加 `--again`。
- `run` 的退出码：都查完、都推成了是 0；有没查完的、名单里没对上的或没推成的是 1，日报里写着是哪一个、为什么。
- 报错不收费。每次花了多少，日报里写着。
- `run` 不再逐次问你，直接在名单里 `每次最多花`、`每月最多花` 的范围内花钱。设了每天自动跑，就等于你已经同意这个上限。

## 文件都在哪

| 文件 | 是什么 |
|---|---|
| `watchlist.txt`、`.env` | 你的名单、Key 和群机器人地址，不会被提交到 Git |
| `data/reports/日期_时间.md`、`.csv` | 日报，和这次看到的每一条（Excel 直接双击打开） |
| `data/monitor.db` | 历史记录（SQLite）：看到过的每条作品的标题（没标题的存正文）、作者、链接、发布时间和各次的数字。换电脑时把整个 `data/` 拷过去 |

发给 DataXAPI 的只有要查的账号和作品的编号、链接或名字，以及关键词；设置、重点词和群机器人地址不发。`data/` 只在你的电脑上，不会自动清理；不想要了就删掉，下次从头记起。

## 加一个平台

在 `monitor.py` 开头的 `PLATFORMS` 里照样子加一段：英文叫什么，搜索、账号作品、作品详情各用哪个接口，编号长什么样。搜索不能按最新排的，就不写“搜索”，这个平台就只能盯账号和作品。接口见[全部接口](https://dataxapi.com/zh/apis/?ref=gh-social-media-monitor)。

互不相关的对象最多同时查 4 个，你的账户许可的更少就按账户的来。

改完跑测试：`python3 test_monitor.py`。全在本机，不连外网、不花钱，一分钟以内。测试会把一次运行的每一步都断一遍再重跑，还会随机出 3,000 轮故障，核对扣费、进度和日报对得上。

## English

**social-media-monitor** tells you each morning what your competitors did on TikTok, Instagram, YouTube and X, and on seven Chinese platforms: who posted something new, which post is growing fast (from what to what, over how long), whose title changed, and what could not be checked in full and why.

One Python file, 3.9 or later, nothing to install. The history stays in a SQLite file on your computer. Each run saves a report and a CSV, and can post to Slack, Discord, Feishu, WeCom or DingTalk. The data comes from [DataXAPI](https://dataxapi.com/?ref=gh-social-media-monitor): pay per call, failed calls are not charged, and you need no account, cookie or developer app on any of the platforms.

[Get a free key: up to 333 trial calls, no card](https://dataxapi.com/signin/?button=gh-social-media-monitor)

### What it can watch

| Platform | Keywords | Accounts | Single posts | Notes | Example list |
|---|:-:|:-:|:-:|---|---|
| TikTok | ✓ | ✓ | ✓ | [TikTok](docs/tiktok.md) | [tiktok.txt](examples/tiktok.txt) |
| Instagram | | ✓ | ✓ | [Instagram](docs/instagram.md) | [instagram.txt](examples/instagram.txt) |
| YouTube, videos and Shorts | | ✓ | ✓ | [YouTube](docs/youtube.md) | [youtube.txt](examples/youtube.txt) |
| X (Twitter) | ✓ | ✓ | ✓ | [X](docs/x.md) | [x.txt](examples/x.txt) |
| Xiaohongshu (RedNote), Douyin, WeChat, WeChat Channels, Bilibili, Weibo | ✓ | ✓ | ✓ | [in Chinese](#每个平台能盯什么) | |
| Kuaishou | | ✓ | ✓ | [in Chinese](docs/kuaishou.md) | |

Instagram, YouTube and Kuaishou search do not list posts by time, so they cannot tell what is new. There you watch accounts and posts.

### What the report looks like

A real run on the evening of December 24, 2026, 54 minutes after the one before it; run once a day, it says “in 24 hours”. The list had accounts and posts of Starbucks, Dunkin’ and CNN and two keywords. It cost $0.0273.

```text
Competitor watch Dec 24 20:36

Nothing big. 8 new. Checked: every account read in full, every keyword read back to the last check, every post found.

This run cost $0.0273. This month: $0.1458 of $1.

TikTok · post “five iconic dance and cheer teams. one road to Na…”

Posts you follow
- five iconic dance and cheer teams. one road to Nationals. we're fueling their j… | likes 57,644 → 58,098, comments 478 → 480, saves 2,260 → 2,281, views 4,473,542 → 4,476,030 in 54 minutes

Instagram · post “five iconic dance and cheer teams. one road to Na…”

Posts you follow
- five iconic dance and cheer teams. one road to Nationals. we’re fueling their j… | likes 107,855 → 108,113, comments 775 → 781 in 54 minutes

YouTube · post “The Road to Nationals | Episode One”

Posts you follow
- The Road to Nationals | Episode One | views 133,127 → 135,381 in 54 minutes

X · account “CNN”

New
- Dec 24 20:02 A wave of homeowners are about to see their mortgage payments jump. Here’s why:… | 10 likes, 0 comments, 0 saves, 3 reposts, 16,861 views
```

Shortened: links, the seven keyword finds and the closing list of what was checked are left out. The TikTok, Instagram and YouTube numbers were checked against the posts’ own pages two minutes later.

### Set it up

**1. Download it and make your list**

```bash
git clone https://github.com/data-x-api/social-media-monitor && cd social-media-monitor
cp examples/tiktok.txt watchlist.txt && cp .env.example .env
```

On Windows write `copy` for `cp` and `py` for `python3`. Open `watchlist.txt` and put in your own. All platforms can go in one list:

```text
[settings]
max per run = 0.5
max per month = 10
priority words = sale, launch, new

[TikTok keywords]
matcha latte

[TikTok accounts]
@starbucks

[Instagram accounts]
https://www.instagram.com/starbucks/

[YouTube accounts]
@starbucks [priority]

[X keywords]
dunkin donuts

[TikTok posts]
https://www.tiktok.com/@starbucks/video/7722545448229031181
```

- A heading is the platform, then `keywords`, `accounts` or `posts`. Under it, one per line.
- An account is the @handle or the profile link. A post is its link.
- `[priority]` at the end of a line, or one of your priority words in a post, puts that post first in the report.
- The report is in the language of the first heading. Write that one in English and everything is in English.

**2. Add your key**

[Create a key](https://dataxapi.com/signin/?button=gh-social-media-monitor) and write it in `.env` after `DATAXAPI_API_KEY=`. If you have signed in with `npx dataxapi login`, that key is used and there is nothing to write. The key is sent only to `https://api.dataxapi.com`.

**3. See the price, then run**

```bash
python3 monitor.py plan    # the most this run can cost, free
python3 monitor.py run     # check once
```

Or skip the download: with [uv](https://docs.astral.sh/uv/), `uvx social-media-monitor plan` and `uvx social-media-monitor run` do the same with the `watchlist.txt` and `.env` of the folder you are in (`pipx install social-media-monitor` works too).

The first run only notes what is there as the starting point. From the second run on you get what changed. A run takes a few minutes and prints a line for each item as it is done. If it is cut off, run the same command again right away: within half an hour it picks up where it stopped.

Or give this to Claude Code, Codex or Cursor:

> Download https://github.com/data-x-api/social-media-monitor into my home folder and read the English part of its README. Write watchlist.txt for me: on TikTok watch the keyword [matcha latte] and the account [@starbucks], on Instagram the account [@starbucks]. Run `python3 monitor.py plan` first and tell me the most it can cost. When I agree, run `python3 monitor.py run`. If the command is cut off, run it again as it was, without `--again`.

### Post it to Slack or Discord

Create a webhook, put its address in `.env`, and every report is posted there. Nothing is sent anywhere until you fill in an address; without one the report is only saved on your computer.

| Where | Line in `.env` | How to get the address |
|---|---|---|
| Slack | `SLACK_WEBHOOK` | [Incoming webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks): create an app, turn on incoming webhooks, choose the channel |
| Discord | `DISCORD_WEBHOOK` | Channel settings, Integrations, Webhooks, New webhook, Copy webhook URL |

The message holds the most active posts of each kind and says how many more are in the saved report. If it cannot be posted, the next run posts it first, at no cost. To post it now: `python3 monitor.py push`.

`run` exits with 0 when everything was checked and posted, and with 1 when something was not finished, could not be matched or was not posted; the report names it.

### Run it every day

On a Mac or Linux, paste this in the `social-media-monitor` folder. It runs at 8:07 each day:

```bash
(crontab -l 2>/dev/null; echo "7 8 * * * cd '$PWD' && '$(command -v python3)' monitor.py run >> data/run.log 2>&1") | crontab -
```

On a Mac, keep the folder out of Desktop, Documents and Downloads, which scheduled tasks may not read. On Windows, with the folder in your user folder:

```bat
schtasks /Create /TN social-media-monitor /SC DAILY /ST 08:07 /TR "cmd /c cd /d %USERPROFILE%\social-media-monitor && py monitor.py run >> data\run.log 2>&1"
```

A missed day is made up on the next run.

### What it costs

Reporting for multiple clients? [Try the three-client example](examples/multi-client/README.md) offline. It covers spending limits, key replacement and a monthly CSV for each client. The walkthrough is in Chinese.

Prices are read from the [live list](https://dataxapi.com/pricing/?ref=gh-social-media-monitor) on every run. At the prices of December 24, 2026, checked once a day for 30 days:

| Watch | A day | A month |
|---|---:|---:|
| 1 TikTok or X account, 1 page | $0.002 | $0.06 |
| 1 Instagram account, 2 pages | $0.004 | $0.12 |
| 1 YouTube channel, videos and Shorts | $0.004 | $0.12 |
| 1 TikTok keyword, 2 to 4 pages | $0.004 to $0.008 | $0.12 to $0.24 |
| 1 X keyword, 1 to 3 pages | $0.002 to $0.006 | $0.06 to $0.18 |
| 1 TikTok video or Instagram post | $0.002 | $0.06 |
| 1 YouTube video | $0.001 | $0.03 |
| 1 X post | $0.0003 | $0.009 |

An account that posts a lot takes more pages, and each page is a call. `run` does not ask before it spends: it stays within `max per run` and `max per month`, in US dollars, and says in the report where it stopped. Setting it to run every day means you have agreed to those limits. What was checked within 6 hours is not checked again unless you add `--again`.

### How it decides

- **New**: not seen before, and published after the last finished check of that account or keyword. Every run reads from the newest post back to the last check, so a day you missed is covered.
- **Found late**: published before the last check but seen for the first time now. Listed apart, not mixed with new posts.
- **Not finished**: the page limit was reached first, or the platform left something out. It is never written as "no change"; the report says how far back it read and about how many pages it would take.
- **Lists that lag**: an account's list on X or Instagram can be an hour or two behind. If it is the same copy as last time, the report says so instead of "no change", and later posts come in the next report. Posts you follow are looked up one by one and do not have this problem.
- **Growing fast**: likes, comments, saves, shares or views up by at least 100 and by at least 50% since the last run. Views need 100 times as many, 10,000. Both numbers are settings: `growing fast from`, `growing fast from percent`.
- **Keywords** come from the platform's own search, which does not hold every post and may differ a little from one search to the next. To catch more, add a second wording of the same thing on its own line.

| Setting | Default | What it does |
|---|---:|---|
| `max per run` | 0.5 | The most one run may cost, in US dollars |
| `max per month` | 10 | The most one month may cost |
| `max keyword pages` | 3 | Pages read for one keyword. Put a platform in front to set it for that one only: `X max keyword pages = 20` |
| `max account pages` | 10 | Pages read for one account |
| `skip if checked within hours` | 6 | Do not check the same thing again within this time |
| `growing fast from`, `growing fast from percent` | 100, 50 | How much a post must gain to count as growing fast |
| `priority words` | | New posts with these words come first, separated by commas |

### Files

| File | What it is |
|---|---|
| `watchlist.txt`, `.env` | Your list, key and webhooks. Git ignores them |
| `data/reports/` | A report (`.md`) and a table (`.csv`, opens in Excel) for each run |
| `data/monitor.db` | The history: title (or text, where there is no title), author, link, time and counts of every post it has seen. Copy the whole `data/` folder when you change computers |

Only the IDs, links or names of the accounts and posts to check, and the keywords, are sent to DataXAPI; settings, priority words and webhooks are not. `data/` stays on your computer and is never cleaned up for you. Delete it when you no longer want it, and the next run starts afresh.

Tests: `python3 test_monitor.py`, offline, free, about a minute.

## License

MIT
