# 龙魂 MOD 工坊

非官方 Windows 工具，适用于《龙魂》Dragon Spirits 的 RPG Maker VX Ace 版本。支持独立地图、剧情、龙魂、技能、天赋、加护和收藏品。需要自行安装游戏，仓库不含游戏本体、原版资源或存档。

![澜灯龙](Mods/tidepool/d_1.png) ![卡片](Mods/tidepool/c_1.png) ![灯芯琥珀](Mods/tidepool/i_1.png) ![潮音贝](Mods/tidepool/i_2.png)

## 安装与试玩

1. 退出游戏和工坊，备份自己的 MOD 与存档。从 [Releases](https://github.com/josnil/dragonspirits-modkit/releases) 下载 DragonSpirits-ModKit-1.5.0.zip，完整解压到一个独立目录。
2. 双击 **Setup.cmd**，确认 Steam 游戏路径或选择含 Game.exe 的游戏目录。安装器会检查文件和权限、配置运行环境、安装游戏接口并打开工坊。升级时会保留已有项目和素材。
3. 以后用游戏目录里的「龙魂MOD工坊.cmd」启动。重启游戏，在有自己队伍且可自由移动时按 F6。启用 MOD 后存档目录独立，全局设置仍共享。卸载游戏接口请先退出游戏，再在项目设置中操作。

## 1.5.0 检查更新

点击左下角「检查更新」查看 GitHub 最新正式版和发布说明。可选启动时每日后台检查，默认关闭。新版安装包下载后校验长度和 SHA-256。确认保存工作并关闭工坊与游戏后，再解压运行 Setup.cmd。1.4.0 及更早版本需要从 Releases 手动升级一次。

## 1.4.0 自动环境配置

- 适用 Windows 10/11，使用系统自带的 Windows PowerShell 5.1。无需提前安装 Python。
- 先检测本机 Python 3.10+、pythonw 和 Tk。通过后不联网。需要补装时，并行测速 Python 官网、清华镜像、华为云和 npmmirror，优先下载最快的来源，失败自动切换。
- 下载包按 [Python 官方发布索引](https://www.python.org/ftp/python/index-windows.json) 的固定 SHA-256 校验。专用环境仅供当前用户使用，不改系统 PATH。离线安装和修复见使用指南。

## 1.3.0 更新

- 支持原作契约条件、参数与自定义 Ruby 判定。模型可提交待审契约函数。
- 点击技能池和天赋名称即可搜索替换。表头支持多列排序和勾选筛选。
- 可批量导入 VX Ace 的 MapNNN.rvdata2 图层与兼容事件，并重映射传送目标。导入限制见使用指南。
- 回潮屿契约后自动领取遗物。旧版已契约但未领过的进度可再次调查蓝火或晶体。升级示例前请备份自改内容。

## 制作 MOD

- 在龙魂页实时预览卡图、六维评级、雷达图和天赋。原作速查支持筛选、排序和技能名称检索。
- 工坊顶部的 MCP 窗口可复制本机 stdio 配置。模型可以建立和校验项目，通过 ruby_api 了解函数，提交代码草稿或绘制遗物像素图标。服务没有图片提取工具。
- Ruby 草稿默认不执行。载入草稿、逐行审核，再按 F5 检查语法。只对可信代码选择「保存并启用」。Ruby 与游戏拥有相同的系统权限，语法检查不能代替安全审查。
- 运行 `python -B ModKit/test_modkit.py` 需要已安装游戏及其本机数据库。

[使用指南](ModKit/使用指南.md) · [示例美术说明](ModKit/澜灯龙美术说明.md)
