# Watch TikTok: keywords, accounts, single videos

Example list: [examples/tiktok.txt](../examples/tiktok.txt). Prices are the listed ones on December 24, 2026; each run reads them from the [live list](https://dataxapi.com/apis/tiktok/?ref=gh-social-media-monitor).

| What to watch | What to write | How it is read | Cost a day |
|---|---|---|---|
| Keyword | `matcha latte` | The past day in full, then the past week until the last check is reached, without repeats | $0.002 a page, usually 2 pages, 4 at most by default |
| Account | `@starbucks` or the profile link | Newest first, back to a day before the last check | Usually 1 page of 10 videos, $0.002 |
| Post | The video link, share text or video ID | Views, likes, comments, saves, shares of that video | $0.002, or nothing when the account is on your list and the video is in its latest page |

**Why two searches for one keyword**: on December 24, 2026 the past-day search for “matcha latte” gave videos that the past-week search left out, so both are read and merged.

**Handles, not display names**: the handle is the part after @ in the profile link. A link copied from the app that starts with vm.tiktok.com works for a video, not for an account.

**An account that posts a lot** takes more pages: 10 videos a page. The default limit is 10 pages.

**Shares are shown, not compared**: TikTok counts the shares of one video in two ways and gives now one, now the other, so a rise in shares would mean nothing. Views, likes, comments and saves are compared.

**中文**：关键词查近一天和近一周两遍，合起来去重；账号写 `@账号名` 或主页链接；作品贴视频链接。中文名单写成 `[TikTok 关键词]`、`[TikTok 账号]`、`[TikTok 作品]`。
