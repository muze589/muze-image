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

装好后直接告诉 Codex 或 Claude Code 你的接口地址和密钥，例如：

> 我的图片接口地址是 https://example.com ，密钥是 sk-xxxx ，帮我配置好，然后画一只在窗台上晒太阳的橘猫

它会测试连接并把配置保存到 `~/.muze-image/config.json`（仅本人可读）。之后直接说要画什么就行。

## 要求

- Python 3.9 或更高版本（脚本只用标准库，不需要安装依赖）
- 一个 OpenAI 兼容的图片接口（`/v1/images/generations` 和 `/v1/images/edits`）

## 更新

```bash
npx skills update
```

或在 cc-switch 里更新。配置和笔记都存在 skill 目录之外（`~/.muze-image/`、项目里的 `.muze-image-notes.md`），更新不会丢。
