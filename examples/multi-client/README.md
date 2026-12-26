# 给三家客户更新作品数据，月末各出一张表

在这个目录里用 Python 3.9 或更新版本运行。下面这条命令只用标准库，哪怕电脑里已有 Key 也不联网。

```sh
python3 clients.py --markup 20
```

打开 `data/demo-2026-12/` 里的三张 CSV。这里用每次 $0.002 演示，按 31 天算。去掉 `--markup 20` 就不加价。

| 客户 | 本月上限 | 发生了什么 | 实扣 | 加价后 |
| --- | ---: | --- | ---: | ---: |
| a 甲 | $3.10 | 每天 50 次，共 1,550 次 | $3.10 | $3.72 |
| b 乙 | $0.01 | 旧 Key 查一次，换 Key 后再查一次 | $0.004 | $0.0048 |
| c 丙 | $0.004 | 查两次，第三次被拒，甲乙照常查 | $0.004 | $0.0048 |

加价只影响你自己的表。Key 上限管的是接口费用。若合同上限含加价，先按合同倒算可花的额度。

## 接入自己的服务

这是给账户管理人用的本地脚本。每家客户一把 Key，由你的服务端按登录客户选择。**不要把 Key、查账命令或全账户用量交给客户**。即使限制了可用平台，同一账户的 Key 也能查整个账户的用量。

1. 在[控制台 API Key 页](https://dataxapi.com/zh/console/keys/?ref=gh-social-media-monitor-clients)分别点「新建 Key」，取能认出的名称，填正数月上限，点「选平台」选抖音，创建后复制保存。可再加日上限。三把都要来自同一账户。所有 Key 共用账户余额、限流额度。要让各家都能用足上限，给其他调用也留足余额和并发。
2. 用自己的密钥管理器把三把 Key 分别放进服务端环境变量 `DX_A`、`DX_B`、`DX_C`，不要写在文件里。安装 [Python SDK](https://dataxapi.com/zh/docs/sdk/?ref=gh-social-media-monitor-clients)，在固定目录登记。

```sh
python3 -m pip install dataxapi
python3 clients.py keys
```

`keys` 免费读取各自的 `/v1/account`，核对名称、月上限和范围。缺月上限或同一把 Key 分给两家会停。它只在 `data/key-ids.local` 保存编号到客户代号的对应关系。请保留并备份，换 Key 后再跑一次会追加新编号。已有程序按同一对应关系调用即可，只用这把 Key 服务这一家。所有命令都由你自己触发。

### 更新一条作品（这一步收费）

把 `VIDEO_ID` 设成一条公开抖音作品的编号。下面只替甲查一次 [视频详情](https://dataxapi.com/zh/apis/douyin/videos/get/?ref=gh-social-media-monitor-clients)，本次上限 $0.002，超过就不执行。

```sh
python3 clients.py refresh a "$VIDEO_ID"
```

输出客户代号、请求号、金额和互动数据。把请求号和你的业务单号一起留在服务端。程序接入时用 `connect("a")`、`connect("b")`、`connect("c")` 创建各自的 SDK 客户端。示例给每次调用带上客户代号 `X-End-User`，不要填个人信息。它只作标记，预算由 Key 控制。SDK 会生成幂等键，自行设置时每笔业务都用独立编号，只有重试同一笔才复用。

- `key_budget_exceeded` 时暂停该客户的任务，其他客户继续，不要换另一家的 Key 重试。
- `insufficient_balance` 时检查账户共用余额。两种错误都可能是 HTTP 402。
- 泄露时立即在旧 Key 的「更多」里停用，核对执行中的请求和剩余预算，再撤销。乙用掉 $0.002 后，新 Key 本月只给 $0.008。各项预算都按剩余量设置，用完先别启用，留空表示不限额。替换 `DX_B` 再跑 `keys`，下个周期手动恢复正常额度。

### 查一笔、算一个月（查账免费）

```sh
python3 clients.py receipt "$REQUEST_ID" --via b
python3 clients.py --markup 20 bill 2026-12
```

`receipt` 凭请求号查接口、完成时间、客户标记、状态、错误和实扣。核对自家业务记录及当时的价格规则。还在执行的先别算钱。`--via` 选查账用的有效 Key，默认 a，**不筛选客户**。这两个命令只供内部用。

`bill` 用 [`/v1/usage`](https://dataxapi.com/zh/docs/billing/?ref=gh-social-media-monitor-clients#usage) 按 Key 编号和接口汇总，按 UTC 完成时间取当月初到下月初，不含下月初。跨月调用的 Key 预算按发起时间记。月中运行只算已结束的部分。读数超过 10,000 行时应缩短查询区间，不能把没读到的行当成零。

- 同一客户换过的 Key 自动合账。实扣用 `charged` 求和，按客户、接口算加价，四舍五入到百万分之一美元再加总。未登记的调用只在终端报次数和金额，请核完再交付。
- 三张表写入 `data/2026-12/`，当月重跑覆盖同名表。无用量的客户也有零合计。只把对应的 CSV 交给该客户。它是用量表，不代收款。

离线自测用 `python3 test_clients.py`。
