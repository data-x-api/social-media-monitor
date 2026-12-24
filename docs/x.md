# Watch X (Twitter): keywords, accounts, single posts

Example list: [examples/x.txt](../examples/x.txt). Prices are the listed ones on December 24, 2026; each run reads them from the [live list](https://dataxapi.com/apis/x/?ref=gh-social-media-monitor).

| What to watch | What to write | How it is read | Cost a day |
|---|---|---|---|
| Keyword | `dunkin donuts`, or X search syntax such as `"cold brew" lang:en -filter:replies` | Newest first until the last check is reached | $0.002 a page of 20, 3 pages at most by default |
| Account | `@CNN` or the profile link | Newest first, back to six hours before the last check, reposts included (they start with RT @) | $0.002 a page of 20 |
| Post | The link of a post | Views, likes, replies, reposts, bookmarks (shown as saves) | $0.0003 |

**A busy keyword** needs more pages. Write `X max keyword pages = 20` under `[settings]`: it applies to X only, and 20 pages cost $0.04. When the limit is hit, the report says how far back it read and about how many pages it would take.

**The account list can be an hour or two behind.** On December 24, 2026 the list of one account came back unchanged for an hour while the post pages had moved on. So the monitor does three things: when it gets the same copy twice it says so and does not write "no change"; it does not call a post fast-growing from two lists less than 3 hours apart; and what was not in the list yet comes in the next report. A post you follow is looked up on its own each time, and that number matched the one on the post's page.

**A pinned post** is not reported as new: what counts is when it was posted.

**An account that posts all day**, such as a news outlet, takes several pages a day; the default limit is 10.

**中文**：关键词按最新排，可以用 X 的搜索语法；账号包括转推（开头是 RT @）。中文名单写成 `[X 关键词]`、`[X 账号]`、`[X 作品]`。
