# liuyiming2024.github.io · 个人主页

静态站点，GitHub Pages 部署。**没有构建步骤，也不该有**：
仓库里看到的就是线上跑的。

## 公共层在哪

七个页面里重复的样式与脚本，源文件只有三份：

| 源文件 | 内联到 | 说明 |
| --- | --- | --- |
| `assets/style.css` | 除 `404.html` 外的 6 个页面 | 基础样式 |
| `assets/fx-plus.css` | 全部 7 个页面 | 效果样式，与 Cloud / Code / Chat 同源 |
| `assets/fx-plus.js` | 全部 7 个页面 | 效果所需 DOM 注入，同上 |

页面里 `<!-- @inline ... -->` 包起来的块是**生成产物**，不要手改。
改完源文件跑：

```bash
python3 scripts/inline-assets.py            # 重新生成
python3 scripts/inline-assets.py --check    # 只校验（CI 也跑这个）
```

`.github/workflows/inline-check.yml` 会同时校验内联块与源文件、
以及 fx-plus 与 Cloud 上游是否一致。

### 为什么还是内联

github.io 在国内经常被干扰，外部样式表请求失败是常态；样式拿不到
页面就完全裸奔。内联后样式随 HTML 一起来，不会单独失败。
抽公共层抽的是**源**，不是加载方式。

### 404.html 是特例

它是轻量跳转页，用自己的一套精简 CSS，不内联 `assets/style.css`；
fx-plus 两块照常由脚本管理。

## 各页面专属内容

`account.html` / `perm.html` / `site.html` / `login.html` /
`docs/index.html` / `index.html` 里 `@inline` 标记之外的
`<style>` 与 `<script>` 是页面自己的业务逻辑，保持原样。

## 档案入口（`index.html` 专属）

页脚那个无文字的「·」是隐蔽触发点。它**不是一道安全门**：

- 按钮默认不在 DOM 里，只有 `SiteIdentity` 从服务端 `whoami` 拿回
  `role === 'owner'` 时才动态插入；退出登录立即移除。
- 连点 5 次 / `Ctrl+Shift+A` 只是「强制复核一次身份」，不弹任何口令框。
  早期那套本机口令已移除 —— 它让任何人都能自己造出入口。
- 跳转地址写在脚本里，翻源码能找到；公开仓库藏不住 URL，也没必要假装能。
  **真正的闸门在 Archive**：`profile_list()` 里的 `acl_require('site.profile')`，
  没权限一个字都不渲染。两道门独立，Archive 用自己的会话，进去还要再登录一次。

不变式由 `scripts/check-archive-entry.py` 钉死，挂在 `inline-check.yml` 里。
