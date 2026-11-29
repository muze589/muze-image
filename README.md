# muze-image

给 Codex、Claude Code 用的画图 skill：通过你自己的图片接口（OpenAI 兼容）生成和修改图片。

- 画图、海报、插画、头像、图标、商品图、汇报页；改图、换背景、换风格、翻译图中文字
- 提示词照你的原话写，不擅自加限定语、免责说明和多余的数字
- 出图后自己看一遍，文字错了、主体缺了会自动重做一次
- 把你的偏好记在笔记里，越用越顺手

## 安装

### 用 skills.sh

需要 Node.js 22.20 或更高版本。

```bash
# Codex
npx skills add muze589/muze-image --skill muze-image -g -a codex

# Claude Code
npx skills add muze589/muze-image --skill muze-image -g -a claude-code
```

### 用 cc-switch

在 Skills 面板添加仓库 `muze589/muze-image`（分支 `main`），然后安装 `muze-image`。

两种方式选一种即可，不要都装。

## 第一次使用

装好后对 Codex 或 Claude Code 说一句：

> 帮我配置 muze-image

它会给你一条命令。在你自己的终端里运行，按提示输入接口地址和密钥：

```
接口地址：https://example.com
密钥（输入时不显示）：
连接正常，配置已保存到 ~/.muze-image/config.json，模型 gpt-image-2
```

密钥由你自己输入，不经过 AI，也不要把它发到对话里。配置只需要做一次，之后直接说要画什么就行。

## 要求

- Python 3.9 或更高版本（脚本只用标准库，不需要安装依赖）
- 一个 OpenAI 兼容的图片接口（`/v1/images/generations` 和 `/v1/images/edits`）

## 更新

```bash
npx skills update
```

或在 cc-switch 里更新。配置和笔记都存在 skill 目录之外（`~/.muze-image/`、项目里的 `.muze-image-notes.md`），更新不会丢。
