# off 的语义归载体，引擎只管开关事务

每个载体用单个 `render(action, text, facts)` 决定 `on`/`off` 要写的字节；返回 `None` 表示文件不应存在。`off` 是删文件、删受管区域、删键还是渲染规范的无代理状态，全部由载体自己的 implementation 决定。引擎不再知道某个载体的例外，也不再按 flag 分支。

载体特有的外部事实（docker 的容器端点）由可选钩子 `prepare(context, action, text, facts)` 提供；普通的 URL 事实、`file_existed` 与 `region_existed` 由引擎从配置与清单构造。`render` 只做文本变换，不读盘、不发消息。文件「原本不存在、将被创建」的进度提示归引擎统一发。`restore` 不经过 `render`：快照与清单是引擎的领域，载体对回放没有可做的决定。

## Why

在此之前，引擎在 `_target_bytes` 里知道三个载体 flag：`delete_created_file`、`region_exists`，以及带着 `remove_region` 回调 `render_off`。于是「off 是什么」被劈成两半：引擎知道 shell 的 rc 必须留下、docker 永不删文件、niri 与 ssh 要删掉 `on` 新建的块；载体只知道怎样写一个区域。新增一个载体时，作者必须理解引擎的分支才能知道自己的 off 语义有没有被正确表达。

`shell.resolve` 还曾把「rc 文件原先是否存在」写到共享 `Context` 上，由 `after_write` 读回，形成一条不在 interface 里的状态通道；文件创建提示也因此散在 npm 的 `render_on` 与 shell 的 `after_write` 两处。

深化的方向是把每个载体的完整 off 语义收进载体，引擎只保留所有载体共有的事务规则：清单、快照、冲突检测、锁、原子写、OFF 不创建缺失文件。

## Considered Options

- **保留引擎的 flag 分支，只统一函数签名**：改动最小，但引擎仍要知道每个载体的 off 例外；新增载体仍要回到引擎里改分支。否决。
- **载体提供三个 OFF 回调（删文件 / 删区域 / 渲染）由引擎挑选**：把分支从引擎挪到载体注册表，但选择逻辑仍在引擎，interface 更宽。否决。
- **把 `render` 做成带副作用的函数继续接收 `Context`**：载体可以发提示与读盘，engine 少一个消息钩子；但 render 不再是可独立验证的文本变换，docker 的外部世界依赖也混在渲染里。否决。
- **让 `restore` 也走 `render`**：载体对快照回放没有决定可做，只是把引擎的职责漏给载体。否决。

## Consequences

- 新增载体只需实现 `resolve`、`read_state`、`render`；需要外部事实时再加 `prepare`，需要写后重载时再加 `after_write`。引擎不再为它改分支。
- `Carrier` 记录收缩为 `resolve`、`read_state`、`render` 三个必需回调，加 `prepare`、`after_write`、`check_rendered`、`managed_fingerprint` 四个可选钩子；`region_exists`、`delete_created_file`、`render_on`/`render_off` 删除。
- `RenderFacts` 携带 `endpoint`、`no_proxy`、`container_endpoint`、`file_existed`、`region_existed`；`region_existed` 在 `prepare` 前为 `None` 时，由载体按当前文本补上，未补则由引擎回退为 `file_existed`（与 shell、docker 的旧语义一致）。
- 清单字段不变：`original_existed` 仍是「首次开关前受管区域是否存在」，只是现在由 `prepare` 阶段的 `facts.region_existed` 提供。
- docker 的容器端点推导从 `render_on` 移到 `prepare`；推导失败仍抛 `CarrierWarning`，引擎把它带进 plan 的 `warning`，开关本身成功。
- `shell.resolve` 不再修改 `Context`；`shell.after_write` 删除；`niri.after_write` 是唯一的写后钩子，`pending_reload` 语义不变。
- `render` 的纯文本变换让载体行为可以直接靠输入输出验证；现有的黑盒 bats 套件（CLI 边界）不需要新增测试缝，只更新 `shell` 创建缺失 rc 时的进度文案断言。
- `resolve` 接收显式 `Paths(home, config_home)`，引擎与只读 status 视图共用同一种形状，`StatusContext` 删除。
