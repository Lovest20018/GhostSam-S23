# S23 首页文案与上游同步说明

更新日期：2026-12-13。

本文描述独立维护的 S23 产品主线 `main`。当前开发源码为 `0.3.3-dev`（build 70）；
独立产品版本与发布规则见 [S23-product-and-releases.zh.md](S23-product-and-releases.zh.md)。
最新正式 Release 为 [0.3.2（build 69）](https://github.com/Lovest20018/GhostSam-S23/releases/tag/s23-v0.3.2)，
源码 `2f53e65`，由 [完整 CI](https://github.com/Lovest20018/GhostSam-S23/actions/runs/49001212781) 构建和校验。
用户真机反馈覆盖此前 build 65 的 root 和重开状态；正式 APK 的验证范围见发布说明。

仓库中英文首页均以 **GhostSam S23** 为项目展示名，介绍 S23 的目标固件、
授权流程和构建方式；应用显示名和首页标题也使用此名称。
GitHub 仓库路径为 `Lovest20018/GhostSam-S23`。

## 当前首页

S23 构建固定使用 standalone 路径和官方 KernelSU。首页标题为 **GhostSam S23**。
首页状态、主卡点击动作和授权提示由同一个状态映射确定。

| 条件 | 主卡标题 | 主卡说明 | 点击行为 |
| --- | --- | --- | --- |
| 已安装管理器，正在检测本应用 su | 正在检查授权 | 请稍候，正在确认 KernelSU 和本应用 su 权限 | 等待检测，不启动执行 |
| 未安装管理器 | 请先安装 KernelSU | 安装官方 KernelSU Manager 3.3.2 后返回 | 不启动执行 |
| 未确认加载，本应用没有 su | 准备获取临时 root | 首次使用或完整重启后，点击开始 | 启动执行；启用自定义文件时先选择文件 |
| 正在执行 | 正在获取临时 root | 请保持等待，进度见执行日志 | 进入执行页，不启动第二次执行 |
| 已确认加载，本应用没有 su | 已加载，等待授权 | 点击打开 KSU，在“超级用户”中授权本应用 | 打开 KSU |
| 已验证本应用 su 可用 | KernelSU 已启用 | 点击打开 KSU；可在管理器中进行软重启 | 打开 KSU |

执行中状态优先于其他状态，避免模块先加载、执行尚未结束时跳到管理器。
检测未完成前不提供执行动作，避免刚打开首页时误点。

未确认加载时，授权提示卡显示：

> 如果 KSU 已显示“已越狱”，无需再次执行。点击打开 KSU，在“超级用户”中
> 授予 GhostSam S23 su 权限，再返回确认状态。

已确认加载、但本应用未获得 su 时，授权提示卡显示：

> KernelSU 已加载。点击打开 KSU，在“超级用户”中授予 GhostSam S23 su 权限后返回。
> 显示“已启用”后，可从首页打开 KSU 进行软重启。

提示卡启动管理器的首页，用户再进入“超级用户”；当前未使用未经验证的
管理器内部页面跳转链接。

“已加载”的证据来自已有模块探测、本次开机记录或当前执行成功结果；
仅凭一次 su 检测失败不能判断模块不存在。无加载证据时使用条件提示，
不误报“已经加载”或“必须再次执行”。

授权后返回首页会重新检测 su，验证成功后同步启用状态和本次开机记录。
设备信息、SELinux、系统工具和可选的自定义文件配置入口继续保留。

## 重新打开后的状态恢复（build 65）

用户反馈：build 64 已成功获取 root，且已在 KernelSU 中授权 GhostSam S23，
但退出后重新打开仍显示“准备执行”。代码检查发现：

- 本地 su 原先只在启动或特定回调中检查一次；首次失败后，后续轮询依赖
  ADB/Shizuku 或旧记录，standalone 模式不能独立等待 su 就绪。
- standalone 已确认模块加载、但当时应用 su 尚未通过时，只在当前 ViewModel
  中保存成功状态；不写入模块加载记录，进程重建后会丢失这项证据。
- 回调式 ON_RESUME 监听在页面已进入前台后才注册时，会错过首次刷新。

build 65 的处理：

- 前台状态使用 `repeatOnLifecycle(RESUMED)`，每次进入前台强制实测
  `/system/bin/su -c id`；失败后每 5 秒重试，成功后停止本轮重试。
  不要求连接 ADB 或 Shizuku，离开前台取消轮询。
- 模块加载成功立即单独保存 `module_loaded_boot_id`，不以应用当时是否有 su
  为条件；同一次内核启动中可跨应用进程恢复，完整重启后因 boot_id 改变失效。
- 模块记录只用于“已加载，等待授权”，不会据此显示“KernelSU 已启用”。
  后者始终要求当前进程实际验证 su 成功。重新进入前台也会绕过 su 缓存。
- 本地 su 结果由一条监测任务更新，避免另一条启动探测把刚检测到的成功覆盖成失败。
- 保留 build 64 的 DirtyFrag、KernelSU 和固件检查策略，本次只修复应用状态恢复。

新增回归测试覆盖无外部通道时重试、加载记录恢复后等待授权、延后加载、
三星隐藏模块目录、前台重新检测授权、取消和恢复轮询；本地共 17 项 Kotlin
和 25 项 Python 测试通过。

最终源码 `7fe1fdcbeb306f7f67bf2b0fc46bf7003ffea847` 的
[完整 CI](https://github.com/Lovest20018/GhostSam-S23/actions/runs/42744246916)
已通过版本检查、驱动和 ksud 构建、APK 单元测试、打包及签名和载荷校验。
下载后再次核对 artifact 摘要、`SHA256SUMS`、包名、build 65、APK v2 签名，
并确认 ksud 与本次构建输入一致、DFR 模块与固定载荷一致。
APK SHA-256：`b3b3a468ed1c92e82bffabad6d6b82c5a45ba06b24570f012733b35a1efa94f4`。

该包使用本次 CI 生成的 debug 签名，与 build 64 不同。安装前需卸载旧测试应用，
安装后重新在 KSU 授权 GhostSam S23，再关闭并重开确认首页状态；
手机现有 root 可以保留，无需为此再次执行获取 root。

2026-11-10，用户安装本次 build 65 后反馈“没什么问题了”。结合本轮针对
重开状态的测试，记录为上述 SM-S9110 / FZJ1 设备的 root 与首页重开恢复正常。
该修复已纳入 `main`，中英文 README 指向此版本的已验证构建。
该反馈未覆盖 One UI 9 或完整重启后的全部流程。

## 文件隔离

| 用途 | 文件 |
| --- | --- |
| S23 状态与动作 | `app/app/src/main/java/com/snothin/ghostsam/ui/screen/s23/S23HomeState.kt` |
| S23 主卡与授权提示 | `app/app/src/main/java/com/snothin/ghostsam/ui/screen/s23/S23HomeCard.kt` |
| S23 英文文案 | `app/app/src/main/res/values/strings_s23.xml` |
| S23 中文文案 | `app/app/src/main/res/values-zh-rCN/strings_s23.xml` |
| 通用页面接入点 | `app/app/src/main/java/com/snothin/ghostsam/ui/screen/HomeScreen.kt` |
| 通用授权返回刷新 | `app/app/src/main/java/com/snothin/ghostsam/ui/screen/HomeEvidence.kt` |

使用独立资源名，不增加重复定义的 source set。S23 的目标不匹配说明和
管理器版本说明也移入上述资源文件。通用首页被改动的三条授权相关文案已恢复为
上游基线值，`HomeCards.kt` 保持上游实现。共享的模块加载日志仍在通用文案中，
因为它与通用 standalone 结果处理对应。

## 本地分支与基线

- `origin`：用户 fork `Lovest20018/GhostSam-S23`。
- `upstream`：原作者仓库 `snothin/GhostSam`。
- `main`：独立维护的 S23 产品主线，按自己的版本与验证结果发布。
- `upstream/main`：fetch 刷新的上游引用；`upstream-track` 是此前保留的本地基线分支。
- `s23/maintenance`：保留此前整理的本地分支，后续同步从最新 `main` 开始。
- 上游基线：`8fa2f68c39119eeea46f059057fecc5f371ee427`，v0.2.4。
- 既有源码保存提交：`5492115`。本轮整理在其后单独提交。
- 最近已审查并合并：`8fa2f68c39119eeea46f059057fecc5f371ee427`，v0.2.4，2026-11-10。
- [合并记录](upstream/2026-11-10-v0.2.4-merge.zh.md)说明组件配套关系、保留的 S23 定制及验证范围。

机器可读的基线、目标设备、KernelSU 固定版本及重点审查路径保存于
`maintenance/s23-baseline.json`。

当前 KernelSU 固定为官方 `tiann/KernelSU` 的 `v3.3.2`
（`fdd2012b811825045f757d6dc502707558f140f7`），由
`scripts/patches/kernelsu-samsung-332.patch` 提供三星兼容层，UAPI 7、
Manager 3.3.2、KMI `android13-5.15`。build 64/65 使用的是旧的 UAPI 5
基线，其真机结论只对应那两次构建，不代表当前载荷。

## 后续审查与选择性移植

在仓库根目录运行：

```powershell
python scripts/check-upstream.py --fetch
```

不访问网络、只检查本地已经获取的上游引用：

```powershell
python scripts/check-upstream.py --json
```

检查器验证上游地址和祖先关系，分别列出整合基线、已审查位置、新增待审查提交，
以及从整合基线起仍需评估的文件。已审查的未采用改动不会从基线差异中消失。
它只生成报告，不执行合并、不改源码、不移动维护分支。报告不是兼容性验证。

决定采用某项改动后，先保存工作目录，再在临时分支移植。下列分支名称仅作示例：

```powershell
git switch main
git status --short
git switch -c s23/upstream-review
```

在此分支选择需要的提交或补丁；遇到包含无关变化的大提交，按组件移植并记录来源。
工作目录有未保存改动时先处理，不能直接覆盖。移植后检查 S23 目标限制、
首页状态和点击动作、standalone 结果处理、资源、构建脚本及 payload 校验。
验证通过后，将临时分支的结果合并回 `main` 并推送；不要把 S23 提交写入 `upstream-track`。
在 `maintenance/s23-baseline.json` 更新 `reviewed_commit` 与审查记录。
选择性移植的改动写入 `adopted_changes`，记录上游来源、本地提交和验证结果。
只有完整接受对应上游历史时才移动 `baseline`；仅完成审查或采用少量补丁不能
把整版标为已合入。不要把 S23 提交写入上游跟踪分支。

应用与 Samsung KernelSU 属于两份独立上游。应用合并期间继续保留固定 KernelSU
提交；内核升级另行核对接口并同源重建产物。

## 构建与验证

`Build GhostSam S23` 对 `main` 推送、PR 与手动运行执行构建和测试，只产出
`ghostsam-s23-apk` artifact。新 `s23-v<versionName>` 标签通过版本、发布说明、
完整构建、载荷与签名检查后发布：无后缀版本为正式 Release，候选版本为 prerelease。
开发版本不能发布，历史 r2/r3 不重发。
S23 版本取自 `app/s23-version.properties`，构建不修改版本文件。

完整 Android 构建仍需要仓库指定的 JDK 21、SDK 37.0、NDK 30、CMake 及同源
UAPI 7 payload。不能使用旧资产跳过检查：

```powershell
cd app
.\gradlew.bat :app:testDebugUnitTest :app:assembleDebug -Ps23Only=true --no-daemon --no-configuration-cache
```

验证覆盖首页状态和动作测试、S23 目标机型测试、独立资源与通用文案检查、
APK 打包校验测试、上游检查器的隔离 Git 仓库测试，以及 Android 资源编译。
完整 APK 构建和真机验证结果需另行记录，不能由这些检查推定成功。

真机仍需覆盖：首次执行、未授权重开、授权后返回、从 GhostSam 打开 KSU、
软重启、完整重启后重新获取权限、目标信息不匹配时停止执行。

原工作目录缺失的 `app/app/src/main/assets/payloads/s26/preload.so` 是本轮之前
已有的删除，保存基线及本轮提交均不包含该删除记录。

## 0.3.0 图标

S23 使用独立的 `ic_s23_launcher` 自适应图标，保留小幽灵造型，采用深墨绿底
与薄荷白主体。图形位于自适应安全区域内，眼睛采用透明镂空，单色主题中仍能辨认。
圆角方形、圆形与单色预览，以及 64/48/32 像素显示效果已检查。
Gradle 通过 manifest 占位符仅为 S23 选择新图标，通用构建继续使用原图标。

## 0.3.0 正式 Release 校验

2026-11-10，仓库更名为 `Lovest20018/GhostSam-S23`，应用显示名称为
GhostSam S23，包名保持 `com.snothin.ghostsam.s23`。
发布提交和 GitHub Release 的发布者均为 `Lovest20018`。

- 标签：`s23-v0.3.0`，源码 `8ead9c04412201310382108c2d8fd2a8bfababea`。
- [完整 CI](https://github.com/Lovest20018/GhostSam-S23/actions/runs/42748731886) 的版本、驱动、ksud、APK 和发布任务均通过。
- Release 已公开，`draft=false`、`prerelease=false`，并核对为 GitHub Latest。
- 下载后再次验证三个附件的大小、GitHub SHA-256 与 `SHA256SUMS`，
  核对包名、0.3.0 / build 66、签名和两个载荷与构建输入一致。
- APK SHA-256：`a1d9372ebce8e2e52090d8fe9916a35bc183211a0d08d48f9a455490f4ea43db`。

发布后 `main` 进入下一开发版本 `0.3.1-dev`（build 67），不会改变已发布附件。

## 0.3.1 发布重跑修复与校验

2026-11-11 发布 `s23-v0.3.1`（build 67），源码 `08b15e621c0a5c13034506873ae51e819efb8c6c`，发布者 `Lovest20018`。

- 已发布版本重跑只校验，首次发布比较所有正式版本；发布任务串行执行。
- 37 项 Python 测试（含 10 项新发布回归）和 actionlint 通过。
  使用 0.3.0 真实元数据运行新发布脚本，确认旧版本直接返回且不调用外部发布接口。
- [完整 CI](https://github.com/Lovest20018/GhostSam-S23/actions/runs/42965364869) 的版本、驱动、ksud、APK、发布任务全部通过。
- 下载后核对三个附件摘要、签名、0.3.1 / build 67、包名和载荷；
  附件与同次 CI artifact 逐字节相同，发布前四个历史 Release 的原有附件与元数据保持不变。
- APK SHA-256：`faa7e2dd7a7fa86256a7f71172e097009521aaf73b4d6ceab0c3492483a7dbf6`。
- 应用运行源码与 0.3.0 相同，无新增真机测试。旧标签的工作流不会追溯更新，勿重跑其发布任务。

发布后 `main` 进入 `0.3.2-dev`（build 68）。

## 0.3.2 KernelSU 3.3.2 适配与校验

2026-12-13 发布 `s23-v0.3.2`（build 69），源码 `2f53e6505d52b6910235b123477b22d3c1171f62`，发布者 `Lovest20018`。

- 内核侧由 `snothin/KernelSU` 基线的 UAPI 5 切换到官方 `tiann/KernelSU` v3.3.2
  （`fdd2012b`）的 UAPI 7；三星兼容层改由 `scripts/patches/kernelsu-samsung-332.patch`
  提供，驱动和 ksud 从同一份已校验源码重建。
- `scripts/prepare-kernelsu.py` 改为校验补丁摘要与补丁后 15 个源码的摘要，重复运行幂等；
  同时修正 `restorecon.rs` 期望摘要被误写成 65 位导致构建必然失败的问题。
- 37 项 Python 测试与 `s23-release.py --tag s23-v0.3.2` 预检通过；
  `exploit/src/common/ksu.h` 以 NDK clang（aarch64、`-Werror`）语法检查通过。
- [完整 CI](https://github.com/Lovest20018/GhostSam-S23/actions/runs/49001212781) 的版本、驱动、ksud、APK 与发布任务全部通过。
- Release 已公开，`draft=false`、`prerelease=false`，并核对为 GitHub Latest；
  附件为 `GhostSam-S23.apk`、`BUILD-INFO.txt`、`SHA256SUMS`。
- APK SHA-256：`e7e89adb7c1a6a24d69b9a2edd40a4b82abf4c5966dc96d5f03c11843077bda2`。
- 本版已由用户于 2026-12-13 在 SM-S9110 上实机验证：安装 build 69 后管理器
  3.3.2 不再提示“需要更新内核”，临时 root 获取成功，软重启后表现与 0.3.1 一致；
  One UI 9 与完整重启后的重新获取回归仍未单独覆盖。

发布后 `main` 进入 `0.3.3-dev`（build 70）。
