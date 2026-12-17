# video · 可选录像与复盘

[框架](../../README.md) · [媒体原文](../../sources/online-control/06_视频与演示录制_video-recorder.md)

录像用于展示、排错和人工复核。保留媒体帧与 session、generation、branch、游戏时刻及 FrameRef 的映射。同一 tick 内有多个状态版本时明确画面对应哪一个。媒体单独落盘，按需用 ArtifactRef 关联。

**验收**　同一父局面分出 A 和 B，能从录像定位到正确分支。漏帧或录制中断可定位，游戏的执行结果单独保存。高频搜索可以完全关闭录像。媒体模块的仓库与发行名称暂留待定。
