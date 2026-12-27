# 龙魂 MOD 工坊

非官方 Windows 工具，适用于《龙魂》Dragon Spirits 的 RPG Maker VX Ace 版本。支持独立地图、剧情、龙魂、技能、天赋、加护和收藏品。需要自行安装游戏，仓库不含游戏本体、原版资源或存档。

![澜灯龙](Mods/tidepool/d_1.png) ![卡片](Mods/tidepool/c_1.png) ![灯芯琥珀](Mods/tidepool/i_1.png) ![潮音贝](Mods/tidepool/i_2.png)

## 安装与试玩

1. 关闭游戏并备份存档。安装带 tkinter 的 Windows Python 3.10 或更高版本，确保 python.exe 和 pythonw.exe 可用。
2. 从 [Releases](https://github.com/josnil/dragonspirits-modkit/releases) 下载工坊 ZIP，把 ModKit、Mods 和启动文件复制到含 Game.exe 的游戏目录。升级前备份自制项目，已编辑回潮屿的用户请保留自己的 Mods。
3. 双击「龙魂MOD工坊.cmd」，在「项目设置」点「重新安装接口」。也可在游戏目录运行 `python -B ModKit/loader.py install`。此操作会在 neoui/epatch/loader.rb 末尾添加加载段。
4. 重启游戏，在有自己队伍且可自由移动时按 F6 进入示例「回潮屿」。启用 MOD 后使用独立存档目录，原作全局设置仍共享。卸载请退出游戏，在项目设置点「卸载接口」。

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
