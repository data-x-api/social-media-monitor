# Watch Instagram: accounts, single posts and Reels

Example list: [examples/instagram.txt](../examples/instagram.txt). Prices are the listed ones on December 24, 2026; each run reads them from the [live list](https://dataxapi.com/apis/instagram/?ref=gh-social-media-monitor).

| What to watch | What to write | How it is read | Cost a day |
|---|---|---|---|
| Account | `@starbucks` or the profile link | The profile grid, until a whole page is older than the last check | Usually 2 pages of 12 posts, $0.004 |
| Post | The link of a post or Reel | Likes and comments, and plays where Instagram shows them | $0.002 |

**Why no keywords**: Instagram search does not list posts by time, so it cannot tell what is new. Put the accounts that post about your topic on the list instead.

**The grid is not always in order**: account owners can pin and rearrange posts. The monitor therefore goes by the publish time of each post and reads on while a page still holds recent ones.

**The account list can be an hour or two behind.** On December 24, 2026 the list of one account came back unchanged for an hour while the post pages had moved on. So the monitor does three things: when it gets the same copy twice it says so and does not write "no change"; it does not call a post fast-growing from two lists less than 3 hours apart; and what was not in the list yet comes in the next report. A post you follow is looked up on its own each time, and that number matched the one on the post's page.

**Comment counts**: the profile grid and the post itself count comments differently, so a post you follow is always looked up on its own and compared with itself.

**中文**：能盯账号和单条帖子、Reels；搜索不按时间排，所以不能盯关键词。中文名单写成 `[Instagram 账号]`、`[Instagram 作品]`。
