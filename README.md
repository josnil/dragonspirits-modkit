# 龙魂 MOD 工坊

非官方 Windows 工具，适用于《龙魂》Dragon Spirits 的 RPG Maker VX Ace 版本。支持独立地图、剧情、龙魂、技能、天赋、加护和收藏品。需要自行安装游戏，仓库不含游戏本体、原版资源或存档。

![澜灯龙](Mods/tidepool/d_1.png) ![卡片](Mods/tidepool/c_1.png) ![灯芯琥珀](Mods/tidepool/i_1.png) ![潮音贝](Mods/tidepool/i_2.png)

## 安装与试玩

1. 退出游戏和工坊，备份自己的 MOD 与存档。从 [Releases](https://github.com/josnil/dragonspirits-modkit/releases) 下载 DragonSpirits-ModKit-2.0.0.zip，完整解压到一个独立目录。
2. 双击 **Setup.cmd**，确认 Steam 游戏路径或选择含 Game.exe 的游戏目录。安装器会检查文件和权限、配置运行环境、安装游戏接口并打开工坊。升级时会保留已有项目和素材。
3. 以后用游戏目录里的「龙魂MOD工坊.cmd」启动。重启游戏，在有自己队伍且可自由移动时按 F6。启用 MOD 后存档目录独立，全局设置仍共享。卸载游戏接口请先退出游戏，再在项目设置中操作。

## 示例 MOD · 最初之雷「霆仪」

![霆仪](examples/first_thunder/art/d_1.png) ![图鉴卡](examples/first_thunder/art/c_1.png)

金蟒龙的先祖霆仪在无声天阙等候挑战。这个四星雷系龙魂示例展示了选招 AI、契约前后剧情和击退至零 CP 时的技能与天赋联动。

[下载独立示例包](https://github.com/josnil/dragonspirits-modkit/releases/download/first-thunder-v1.0.1/first_thunder-1.0.1.dsmod) · [试玩说明与源码](examples/first_thunder/) · [查看待审代码](examples/first_thunder/drafts/battle_1.txt)

在工坊 2.0.0 的「管理器 → 导入包」安装，无需回潮屿。新装默认停用。完整战斗效果需要在霆仪的事件代码页载入草稿、人工审核后启用，再启用项目并重启游戏。

## 2.0.0 管理器与战斗 AI

- 在管理器中启停、检查冲突、预览存档路径、导入和导出 .dsmod。代号作为命名空间，支持版本依赖、互斥和跨项目引用。旧版项目继续使用原槽位和存档目录。
- 在「创作工具」中配置敌方选招、战斗事件、自定义状态和数据插件。可导入随附的「潮汐战术.dsplugin」在回潮屿试用。对练使用简化模型，实际战斗请在游戏内验证。
- 支持剧情流程图、区域绘制与复制、批量编辑、引用查询、撤销重做和自动暂存。MCP 同步支持管理、自测与分发，导入包中的 Ruby 一律进入待审区。
- 升级前请关闭游戏与工坊并备份。升级后重启 MCP 服务。详见[使用指南](ModKit/使用指南.md)。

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
