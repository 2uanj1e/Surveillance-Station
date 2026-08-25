# 9.3.0-12139 x86_64 全包审计（2026-08-25）

## 状态与结论

- 审计分支：`codex/audit-12139-hidden-checks`
- 审计基线：上游合并提交 `29490de0b383d91936c712d58cc15e7e510a7529`
- 当前工作仅保存在本地；没有 push，也没有新建或更新远端 PR/Issue。
- **确定需要修正的一项**：撤销 `sbin/sscmshostd` 的两个入口短路，使其恢复为 12139 官方字节。
- **继续保留的实验项**：`sbin/sscamerad` 的两个 9.3 异常状态覆盖点。
- **新增观察项**：`sbin/sswebstreamd` 的 93,600 秒 `blMux` 门；它可能影响浏览器 MixStreamer，但不在本地 MP4 录像路径，本轮不加入 payload。
- 其余 207 个 ELF 的分层扫描和核心文件语义复核没有发现另一处应立即加入的高置信补点。

## 输入与覆盖范围

### 12139 官方包

```text
SurveillanceStation-x86_64-9.3.0-12139.spk
SHA-256 a80b470c66677a01ac886c18db52bc1a9130f1b77b0501c102df9487455b37c6
decrypted package.tgz SHA-256 5383aa0e2529aa631b456c87a171ffa931c76696912f49321d1433cd99254ef5
```

- 12,489 个普通文件；
- 207 个 x86-64 ELF；
- 每个文件已生成路径、大小和 SHA-256 清单；
- 每个 ELF 已做授权、过期、共享内存、I-frame、录像和时间立即数初筛；
- 对高风险命中及历史补丁继承者做了函数级控制流复核。

官方包来自 [Synology Surveillance Station 归档](https://archive.synology.com/download/Package/SurveillanceStation/9.3.0-12139)，解包工具为公开的 [SynoXtract](https://github.com/prt1999/SynoXtract)。

### 对照版本

```text
9.2.3-11755 x86_64 SPK SHA-256
339325c23383177a00e14b7f5c1ad932ad7890914220f55ad6d5308159254b97
```

- 9.2.3 全包：198 个 ELF；
- 与 12139 同路径 ELF：196 个，其中 23 个逐字节相同、173 个有版本变化；
- 12139 新增 11 个 ELF、移除 2 个旧 protobuf ELF。

12133 官方 SPK 已被撤档，原下载地址当前返回 CloudFront 403。仓库保留的 12 个权威 12133 运行时文件仍已逐字节与 12139 对比：8 个相同，变化集中于 `libssutils.so`、`sscamerad`、`sscmshostd`、`ssroutined`。Synology 的 12133 说明也明确写明该版本已由 12139 取代，其中一项原因是录影服务器升级后授权计数不正确导致警告残留；参见 [官方发布说明](https://www.synology.com/en-us/releaseNote/SurveillanceStation?model=DS218%2B)。

## 1. 确定修正：恢复 `sscmshostd`

原本的 9.2.5 函数结构是：

```text
MonoTime/期限前置门 + SlaveDataCache::SyncToFile 业务主体
```

9.3 已删除前置期限门，只保留每 3,600 秒执行的三份 `SlaveDataCache::SyncToFile` 主体。此前的 12139 payload 仍在函数入口直接返回，因此不再绕过任何期限门，只会关闭 CMS slave-data cache 同步。

本地候选已撤销以下两处旧修改：

```text
0x225E0: 31 C0 C3 -> 53 48 89
0x23540: 31 C0 C3 -> 41 54 55
```

修正后 payload 与官方文件逐字节一致：

```text
sbin/sscmshostd
SHA-256 7654d6660c0d5bfd74d13e38de76cb67d1a10c4e05090164344adb68f26da0e9
changed_bytes=0
```

`verify.sh` 现在额外断言 payload 中的 `sscmshostd` 必须与官方基线完全一致。

## 2. 保留但仍待实机验证：`sscamerad`

当前两个修改保持不变：

| 文件偏移 | 官方字节 | 本地候选 | 效果 |
|---:|---|---|---|
| `0xB58A9` | `75 1D` | `EB 45` | 直接到正常合流点 `0xB58F0`，不执行会设置 `MediaBlock::SetFlags(4)` 并清除 extra data 的异常分支。 |
| `0xCFF2D` | `0A 44 24 23` | `90 90 90 90` | 不把不透明覆盖值 OR 入真实 `MediaBlock::IsAVC1()` 结果。 |

第一点也可写成 `0xB58A9 NOP2 + 0xB58C6 EB28`。两种形式对可见状态等价：唯一写副作用 `lock cmpxchg [r14+8],rsi` 位于 `0xB589E`，在分支之前；被单跳省略的部分只有读取、时间差绝对值和 `cmp 93600`。`0xB58F0` 会立即覆盖 flags，后续调用也会覆盖相关临时寄存器。现有 `EB45` 少改两个字节，因此保留。

`StmMuxerExec::ChkExceedTimeClosing` 的 1,200 秒保护仍保持官方字节：

```text
0xD6882: 81 FE AF 04 00 00
0xD688F: 7E 3F
```

没有发现直接的 3,000 秒常量。当前时间关系仍是运行配置中的约 1,800 秒分段点，加上旧有 1,200 秒等待 I-frame/header-reservation 的保护期。静态分析不能代替超过 3,000 秒的录像、分段和回放测试。

## 3. 新发现但本轮只观察：`sswebstreamd`

9.2.3 的 `MixStreamer` 构造函数直接读取请求参数 `blMux`。9.3 新增了一个共享状态/时间门：

```text
sbin/sswebstreamd
file 0x2F935 / VA 0x42F935
cmp rdx, 0x16DA0            # 93,600 seconds
```

当状态非零或时间差超过 93,600 秒时，代码在 `0x42F369` 强制：

```text
mov byte [this+0x4F0], 0    # blMux=false
```

后续两个 mux 对象初始化会被短路。潜在表现是请求 `blMux=true` 的浏览器 MixStreamer 黑屏或无输出；它不控制 RTSP 入站或本地 MP4 muxer。

已验证的独立实验候选为：

```text
0x2F363: 0F 84 B7 05 00 00 -> E9 5D 04 00 00 90
```

该候选本轮**没有写入 payload**。只有在复现“浏览器 Live View 黑屏、RTSP 和本地录像仍正常”时，才单独做 A/B 测试，避免把 WebSocket 与 MP4 两条路径混在同一变量中。

## 4. 当前 12 个 selected 文件

| 文件 | 结论 |
|---|---|
| `lib/libssutils.so` | 五个 SSKey 核心点和三个 endpoint 点均准确映射；旧 `ShmStreamFifo::GetValidFrame` 时间门在 9.3 已删除。 |
| `lib/libssffmpegutils.so` | 旧 CommonCfg 门在 9.3 已删除；保持官方。 |
| `sbin/sscmshostd` | 旧前置期限门已删除，入口短路属于残留副作用；本地已恢复官方。 |
| `sbin/sscamerad` | 两个异常状态覆盖点保留；1,200 秒保护不改；需实机验证。 |
| `sbin/sscored` | 旧两点准确映射；保持当前修改。 |
| `sbin/ssdaemonmonitord` | 旧 flag 点准确映射；保持当前修改。 |
| `sbin/ssexechelperd` | 旧 MonoTime 分支在 9.3 已删除；保持官方。 |
| `sbin/ssroutined` | 两个授权 reconciliation 点准确映射；另外两个旧时间门已删除。 |
| `sbin/ssmessaged` | 入口点覆盖 9.3 合并后的 scheduler/helper 路径；保持当前修改。 |
| `sbin/ssnotifyd` | 现有 MonoTime/CommonCfg 调用在 9.2.5 已存在，属于通知配置和过期管理；不加入 payload。 |
| `sbin/ssrtmpclientd` | 旧授权缓存门仍可映射，但只在 RTMP 路径且该文件后来被主动移出安装清单；不加入。 |
| `webapi/Camera/...Camera.so` | 九个历史配额门均可映射，但属于导入、向导、保存、枚举和操作接口；不加入。 |

## 5. 全包核心运行时复核

| 文件/范围 | 结论 |
|---|---|
| `lib/libssshm.so` | 9.2.3 与 9.3 的 20 个标准授权符号集合、对应函数尺寸及调用结构一致；新增项主要为 DVA/对象清理。 |
| `lib/libssrecording.so` | 新增 Btrfs `UsedMB/QuotaMB`、低空间强制轮转百分比和 hybrid 元数据；没有标准摄像头授权或 3,000 秒门。 |
| `webapi/License/...License.so` | 新增授权导出、迁移/安装日期和固件配额分类；`SSKey::IsExpired()` 只用于导出表的 `status_expired` 字段。 |
| `Info.so` / `Stream.so` / `CMS.so` | 授权导入数量与 9.2.3 相同，命名 handler 的授权调用目标和次数一致。 |
| `Recording.so` | 使用新的强制轮转百分比；没有标准授权导入。 |
| `IOModule.so` 的 `blNeedLicense` | I/O 模块枚举接口是否附带授权统计的显式选项，不是普通摄像头暗门。 |
| `libsswebapiDSM5.so` 的 `GetMonoTimeSec` | 只用于批量任务 100–1,020 秒等待上限，不是常驻计时器。 |
| DVA、IVA、Transactions、Axis、Face 高分命中 | 主要是车牌、计数、门禁或人脸增值功能授权，未进入普通摄像头 MP4 分段路径。 |

## 6. 历史门：已映射，按症状启用

这些门在 12139 中真实存在，但不是 9.3 新增，也没有证据表明它们触发当前约 3,000 秒停录。项目后来主动停止部署这些文件，9.2.5 标准 payload 也不包含它们。

| 症状 | 12139 候选 | 当前决定 |
|---|---|---|
| 所有摄像头同时被禁用，出现 `exceeds license count / Disable all devices` | `ssctl 0x1FBD6` | 观察 |
| Action Rule 与授权过期/计数更新同时失效 | `ssactruled 0x27EC7`, `0x28CDD` | 观察 |
| RTMP 在库存密钥缓存到期后中断 | `ssrtmpclientd 0x12055` | 观察 |
| 摄像头导入、批量保存、枚举或配额接口失败 | `Camera.so` 九点：`0xCF870`, `0x14BC2D`, `0x14D261`, `0x14E906`, `0x150A2D`, `0x1611FC`, `0x1B856D`, `0x2144B7`, `0x219506` | 观察 |
| `ssapid` 旧周期门 | 9.3 已整体删除 | 排除 |

直接把这些文件加入全局 `PATCH_FILES` 还会影响既有 9.2.4/9.2.5 payload。如果后续实证需要，应先把安装清单改为按版本选择，再单独验证对应语义组。

## 7. 实机验收

### 本地 MP4 / `sscamerad`

1. 同一摄像头、编码参数、录像计划和分段设置；
2. 连续运行至少 65 分钟；
3. 至少完成两次 MP4 分段；
4. 3,000 秒后继续创建新文件；
5. 分段点前后文件都可回放；
6. 日志不出现 `Exceed header reserved time but no I frame`；
7. PCAP 中的 IDR 与 muxer 识别状态一致；
8. 回滚后恢复官方 `sscamerad` SHA-256。

### CMS 缓存修正

1. `sscmshostd` 安装后 SHA-256 为 `7654d666...da0e9`；
2. 运行超过 3,600 秒；
3. 三份 SlaveDataCache 正常刷新，无新增 SyncToFile 错误；
4. CMS 页面和录影服务器状态不回退。

### `sswebstreamd` 观察项

只有出现浏览器 Live View 黑屏时才启用独立实验，并同时确认 RTSP、DS cam、本地录像和 WebSocket/MixStreamer 哪一条路径实际失败。

## 工件

- 原始基线：`official/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139`
- 本地候选：`patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139`
- 机器清单：`patch-manifest.json`
- 字节差异：`BINARY_DIFF.tsv`
- 验证记录：`VERIFICATION.md`
- 仓库级回滚：`rollback.sh`
- NAS 包文件回滚：`./activated.sh -r`
