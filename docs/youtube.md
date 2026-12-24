# Watch YouTube: channels, single videos and Shorts

Example list: [examples/youtube.txt](../examples/youtube.txt). Prices are the listed ones on December 24, 2026; each run reads them from the [live list](https://dataxapi.com/apis/youtube/?ref=gh-social-media-monitor).

| What to watch | What to write | How it is read | Cost a day |
|---|---|---|---|
| Channel | `@starbucks`, the channel link, or the ID that starts with UC | Shorts and videos are two lists on YouTube; both are read every time, back to a day before the last check | 2 pages, $0.004 |
| Post | The link of a video or Short | Views, likes, comments | $0.001 |

**Why no keywords**: YouTube search gives no publish time and cannot be sorted by newest, so it cannot tell what is new. Watch the channels in your field instead.

**Old custom links** such as youtube.com/c/name: open the channel and copy the link with @ in it.

**Likes and comments in the channel list** are often missing; the report leaves them out rather than writing 0. Put a video under posts to get them.

**"time unknown" next to a new video**: the channel's list sometimes comes without publish times. The list runs from newest to oldest, so a video that stands above one already seen is new, and one below an old video is old. A premiere is reported when it goes live, not when it is announced.

**Title changes** are reported for the videos you put under posts, not for whole channels. The title in a channel's list can differ from the one on the video's own page: on December 24, 2026 two CNN videos had one title in the list and another on the page.

**中文**：一个频道的视频和 Shorts 两个列表都看；搜索不给发布时间，所以不能盯关键词。中文名单写成 `[YouTube 账号]`、`[YouTube 作品]`。
