# liuyiming2024.github.io · 个人主站

全系列的总入口：项目展示、统一账号、公共资源层都在这里。静态站点，GitHub Pages 部署，**没有构建步骤**——仓库里看到的就是线上跑的。

## 站点板块

| 页面 | 作用 |
| --- | --- |
| `index.html` | 项目入口与关于本站 |
| `login.html` / `account.html` / `perm.html` / `site.html` | 统一身份：登录、账号、权限、站点管理 |
| `docs/index.html` | 使用说明 |
| `404.html` | 轻量跳转页 |

统一身份由 `assets/identity.js` 的 `SiteIdentity` 提供，服务端 `whoami` 返回角色；各项目共用同一套会话、账号区样式与效果公共层。系列级公共资源（基础样式、效果层、身份服务）只在主站维护，再同步到各项目副本。

## 公共层

七个页面重复的样式与脚本，源文件只有三份：

| 源文件 | 内联到 | 说明 |
| --- | --- | --- |
| `assets/style.css` | 除 `404.html` 外的 6 个页面 | 基础样式 |
| `assets/fx-plus.css` | 全部 7 个页面 | 效果样式，与 Cloud / Code / Chat 同源 |
| `assets/fx-plus.js` | 全部 7 个页面 | 效果所需 DOM 注入，同上 |

页面里 `<!-- @inline ... -->` 包起来的块是**生成产物**，不要手改；改完源文件跑：

```bash
python3 scripts/inline-assets.py            # 重新生成
python3 scripts/inline-assets.py --check    # 只校验（CI 也跑这个）
```

抽公共层抽的是**源**，不是加载方式：github.io 在国内常被干扰，外部样式表单独请求失败是常态，内联后样式随 HTML 一起来。`.github/workflows/inline-check.yml` 同时校验内联块、源文件一致性，以及 fx-plus 与 Cloud 上游是否一致。

`404.html` 是特例：用自己的精简 CSS，不内联 `assets/style.css`，fx-plus 两块照常由脚本管理。`@inline` 标记之外的 `<style>` 与 `<script>` 是各页面专属业务逻辑。

## 档案入口

`index.html` 页脚那个无文字的「·」是隐蔽触发点，**不是安全门**：按钮默认不在 DOM 里，只在 `SiteIdentity` 从服务端确认 `role === 'owner'` 时动态插入，退出登录立即移除；连点 5 次或 `Ctrl+Shift+A` 只是强制复核一次身份。跳转地址写在脚本里，公开仓库藏不住 URL，真正的闸门在目标侧自己的会话与鉴权，两道门独立。不变式由 `scripts/check-archive-entry.py` 钉死，挂在 `inline-check.yml` 里。

> 待处理：当前 `ARCHIVE_URL` 指向的 `Archive` 仓库已清空并列入待删，入口需改指主站内账号/站点页或新归档位置。

## 约定与许可

- 新增项目在 `index.html` 的卡片区加一张卡，不在文末追加补记；README 只维护总表。
- 仓库名即 Pages 路径，保持现状不改；简介统一用「中文名 · 一句话定位」。
- 源码保留所有权利，许可口径以 [LICENSE](LICENSE) 为准；归档的第三方资料权利归原权利人。
