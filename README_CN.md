# 牛鼻 PPT (Newbie PPT) — 面向中文用户的本地 AI 原生 PowerPoint 工作台

[![版本](https://img.shields.io/badge/版本-1.0.0-blue)](https://github.com/hongge-ai/newbie-ppt/releases) [![MIT 许可证](https://img.shields.io/badge/许可证-MIT-green)](./LICENSE)

[English](./README.md) | 中文

牛鼻 PPT v1.0 帮助中文职场人和初次使用 AI 的朋友把主题或手头的资料做成可编辑的 PowerPoint 演示文稿，全程无需写代码。选好示例、确认大纲后，就能在浏览器中实时预览每一页，最后导出成片。

## 三步快速开始

1. **获取项目。** [下载压缩包](https://github.com/hongge-ai/newbie-ppt/archive/refs/heads/main.zip)并解压，或运行 `git clone https://github.com/hongge-ai/newbie-ppt.git` 克隆仓库。
2. **打开工作台。** 在项目文件夹中，Windows 用户双击 `start.bat`，Linux 或 macOS 用户在终端运行 `./start.sh`。启动脚本会按需安装 `uv`，在独立的 Python 环境中安装项目依赖，并自动在浏览器中打开本地工作台。
3. **接入 AI 助手。** 从工作台一键复制 MCP 配置，粘贴到助手的 MCP 设置中。根据客户端选择 `stdio` 或 `Streamable HTTP`。可选用 Codex、Claude Code、AGY、Trae、Qoder、WorkBuddy，以及支持 MCP 的豆包工作台版本。试着说一句「帮我做一份季度汇报，先看看有哪些示例」。如果已经在网页提交任务，把任务页的接力口令复制给助手即可继续。

项目文件和导出的成片都保存在本机。你可以自由选择助手和模型，哪些内容会发送给服务提供方取决于它们的设置。

## 四步完成第一份演示文稿

1. **选择精选示例**，确定演示文稿的视觉风格。
2. **填写主题或提供参考资料。** 可以上传 PDF、Word 或 Markdown 文件，也可以提供网页链接。
3. **审阅大纲。** 需要调整时提出修改意见，确认后开始制作幻灯片。
4. **逐页预览并导出。** 在工作台实时查看生成的页面，然后下载原生 `.pptx`。在 PowerPoint 中可以改文字、移动形状、更新图表或替换图片。

## 精选成片预览

| 中国电信 2025 年业绩解读 | 注意力机制论文解读 | 中国早餐图鉴 |
| --- | --- | --- |
| ![企业业绩汇报预览](./docs/assets/screenshots/preview_china_telecom_2025.webp) | ![解读 Transformer 模型的技术演示预览](./docs/assets/screenshots/preview_attention_is_all_you_need.webp) | ![像素风中国早餐插画预览](./docs/assets/screenshots/preview_pixel_breakfast_atlas.webp) |

<details>
<summary>进阶功能与开发文档</summary>

- [中文文档](./docs/zh/)介绍模板、动画与旁白等进阶功能。
- [MCP 服务指南](./skills/ppt-master/scripts/docs/mcp_server.md)列出客户端配置与可用工具。
- [v1.0 发布规格](./docs/zh/v1-release-spec.md)说明主流程与发布验收标准。

</details>

## 致谢与开源协议

牛鼻 PPT 基于 Hugo He 的 [ppt-master](https://github.com/hugohe3/ppt-master) 开发。感谢上游贡献者提供可生成原生可编辑 PowerPoint 文件的工作流程。两个项目均采用 [MIT 许可证](./LICENSE)。
