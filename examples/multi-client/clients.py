"""python3 clients.py runs a December example offline. See README.md before using your own keys."""
import argparse
import csv
import json
import os
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

CLIENTS = {"a": "甲", "b": "乙", "c": "丙"}
IDS = Path("data/key-ids.local")
VIDEO = "douyin.videos.get"
MICRO = Decimal("0.000001")


def period(month):
    start = datetime.strptime(month, "%Y-%m")
    if start.strftime("%Y-%m") != month:
        raise ValueError("请按 YYYY-MM 填写月份。")
    end = start.replace(year=start.year + 1, month=1) if start.month == 12 else start.replace(month=start.month + 1)
    return dict(since=start.isoformat() + "Z", until=end.isoformat() + "Z")


def attach(owners, key_id, client):
    if owners.setdefault(key_id, client) != client:
        raise ValueError("同一把 Key 不能分给两家，请检查环境变量。")


def export(rows, owners, month, markup, folder):
    # A row is the service's total for one key and endpoint. Keep unassigned calls out.
    bills = {client: {} for client in CLIENTS}
    other = Decimal(0)
    other_calls = 0
    for row in rows:
        client = owners.get(row["key_id"])
        if client is None:
            other += Decimal(row["charged"])
            other_calls += row["calls"]
            continue
        totals = bills[client].setdefault(row["capability"], [0, 0, Decimal(0)])
        totals[0] += row["calls"]
        totals[1] += row["settled"]
        totals[2] += Decimal(row["charged"])

    if other_calls:
        print(f"另有未分配的 {other_calls} 次，${other}，已排除。交付前核对是否漏登记旧 Key。")
    folder.mkdir(parents=True, exist_ok=True)
    for client, lines in bills.items():
        path = folder / f"{client}.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(["客户", "月份 UTC", "接口", "调用次数", "交付次数", "实扣 USD", f"加价 {markup}% USD", "合计 USD"])
            total = [0, 0, Decimal(0), Decimal(0), Decimal(0)]
            for endpoint, (calls, settled, cost) in sorted(lines.items()):
                extra = (cost * markup / 100).quantize(MICRO, rounding=ROUND_HALF_UP)
                amounts = [calls, settled, cost, extra, cost + extra]
                writer.writerow([client, month, endpoint, *amounts])
                total = [a + b for a, b in zip(total, amounts)]
            writer.writerow([client, month, "合计", *total])
        print(f"{CLIENTS[client]} {path}  {total[0]} 次，实扣 ${total[2]}，含加价 ${total[-1]}")


def demo(markup):
    print("离线演示，所有编号、用量和价格都是示例。")
    owners = {"A": "a", "B": "b", "C": "c"}
    limits = {"A": Decimal("3.10"), "B": Decimal("0.01"), "C": Decimal("0.004")}
    receipts = {}

    def refresh(key):
        cost = Decimal("0.002")
        if key not in limits:
            print(key, "已停用")
        elif limits[key] < cost:
            print(key, "key_budget_exceeded，停止本客户")
        else:
            limits[key] -= cost
            receipts[len(receipts) + 1] = dict(key_id=key, capability=VIDEO, calls=1, settled=1, charged=str(cost))

    refresh("C")
    refresh("C")
    refresh("C")
    refresh("B")
    limits["B2"] = limits.pop("B")
    attach(owners, "B2", "b")
    print(f"乙换 Key，剩余月额度 ${limits['B2']}，保留原编号合账")
    refresh("B")
    refresh("B2")
    for _day in range(31):
        for _ in range(50):
            refresh("A")
    print("查乙的第 3 号请求", receipts[3])
    export(receipts.values(), owners, "2026-12", markup, Path("data/demo-2026-12"))


def connect(client):
    from dataxapi import DataXAPI

    var = "DX_" + client.upper()
    if not os.getenv(var):
        raise ValueError(f"请在服务端设置 {var}")
    return DataXAPI(os.environ[var], source="gh-social-media-monitor-clients", end_user=client)


def run(args):
    owners = json.loads(IDS.read_text(encoding="utf-8")) if IDS.exists() else {}
    if args.action == "keys":
        for client in CLIENTS:
            key = connect(client).account()["key"]
            monthly = key["budget"]["monthly"]
            if monthly["limit"] is None:
                raise ValueError(f"{client} 未设月上限，请先在控制台设置。")
            attach(owners, key["id"], client)
            print(client, key["name"], "月预算", monthly, "接口数", len(key["scopes"]) if key["scopes"] is not None else "不限")
        IDS.parent.mkdir(parents=True, exist_ok=True)
        IDS.write_text(json.dumps(owners, indent=2) + "\n", encoding="utf-8")
        return

    dx = connect(args.client)
    key = dx.account()["key"]
    if owners.get(key["id"]) != args.client:
        raise ValueError("当前 Key 与客户没有对应，请核对后运行 keys。")
    if args.action == "bill":
        if set(owners.values()) != set(CLIENTS):
            raise ValueError(f"客户登记不完整，请检查 {IDS}。")
        query = period(args.month)
        usage = dx.usage(group_by=["key_id", "capability"], **query)
        export(usage["rows"], owners, args.month, args.markup, Path("data") / args.month)
    elif args.action == "receipt":
        record = dx.calls.get(args.request_id)
        print({k: record[k] for k in ("request_id", "end_user", "capability", "finished_at", "status", "result_status", "error_code", "charged")})
    else:
        if key["budget"]["monthly"]["limit"] is None:
            raise ValueError("这把 Key 没有月上限，已停止。")
        reply = dx.call(VIDEO, id=args.video_id, options={"max_price": "0.002"})
        print(args.client, reply["request_id"], reply["meta"]["billing"]["amount"], reply["data"]["item"].get("metrics"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--markup", default="0", help="加价百分数，例如 20")
    commands = parser.add_subparsers(dest="action")
    commands.add_parser("keys", help="核实并登记三把 Key 的编号")
    bill = commands.add_parser("bill", help="按 UTC 完成时间导出月报")
    bill.add_argument("month", help="YYYY-MM")
    receipt = commands.add_parser("receipt", help="内部核账，查询账户内一笔请求")
    receipt.add_argument("request_id")
    for command in (bill, receipt):
        command.add_argument("--via", dest="client", choices=CLIENTS, default="a", help="用同账户哪把有效 Key 查账")
    refresh = commands.add_parser("refresh", help="付费，查一次抖音视频详情，单次上限 $0.002")
    refresh.add_argument("client", choices=CLIENTS)
    refresh.add_argument("video_id")
    args = parser.parse_args()
    try:
        args.markup = Decimal(args.markup)
    except InvalidOperation:
        parser.error("加价请填写数字")
    if not args.markup.is_finite() or args.markup < 0:
        parser.error("加价须为非负百分数")
    if args.action is None:
        return demo(args.markup)

    from dataxapi import APIConnectionError, DataXAPIError

    try:
        run(args)
    except DataXAPIError as error:
        reason = {"key_budget_exceeded": "只暂停这个客户，不换 Key 重试",
                  "insufficient_balance": "请检查账户共用余额"}.get(error.code, "核对调用记录")
        parser.exit(1, f"{error.code}  {reason}  request_id={error.request_id}\n")
    except APIConnectionError:
        parser.exit(1, "没有收到答复，先核对调用记录，避免重复执行。\n")
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
