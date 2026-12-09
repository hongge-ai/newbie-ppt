# Xiaobai PPT (小白 PPT) — A local AI workbench for native PowerPoint presentations

[![Version](https://img.shields.io/badge/version-1.0.0-blue)](https://github.com/hongge-ai/xiaobai-ppt/releases) [![MIT license](https://img.shields.io/badge/license-MIT-green)](./LICENSE)

English | [中文](./README_CN.md)

Xiaobai PPT helps Chinese-speaking professionals and first-time AI users turn a topic or source material into an editable PowerPoint presentation without writing code. Choose an example, review the outline and preview each slide as it appears in your browser, then export your deck.

## Quick start in three steps

1. **Get the project.** [Download the ZIP](https://github.com/hongge-ai/xiaobai-ppt/archive/refs/heads/main.zip) and extract it, or run `git clone https://github.com/hongge-ai/xiaobai-ppt.git`.
2. **Open the workbench.** In the project folder, double-click `start.bat` on Windows or run `./start.sh` in a terminal on Linux or macOS. The launcher installs `uv` if needed, sets up project dependencies in an isolated Python environment and opens the local workbench in your browser.
3. **Connect your AI assistant.** Copy the MCP configuration from the workbench into your assistant’s MCP settings. Choose `stdio` or `Streamable HTTP` according to your client. Options include Codex, Claude Code, AGY, Trae, Qoder, WorkBuddy and MCP-enabled editions of the Doubao workspace. Try “Help me make a quarterly review. Show me the available examples.” If you already submitted a task in the browser, copy its prompt into the assistant to continue.

Your project files and exports are stored on your computer. You choose the assistant and model, and their settings determine what content they send to a provider.

## Make your first deck

1. **Choose a curated example** to set the visual direction.
2. **Add a topic or reference material.** Upload a PDF, Word document or Markdown file, or supply a web page link.
3. **Review the outline.** Request changes or confirm it to start slide production.
4. **Preview and export.** Watch each slide appear, then download the native `.pptx`. In PowerPoint you can edit text, move shapes, update charts and replace pictures.

## Featured presentations

| China Telecom’s 2025 results | Attention Is All You Need | Illustrated atlas of Chinese breakfasts |
| --- | --- | --- |
| ![Corporate results presentation](./docs/assets/screenshots/preview_china_telecom_2025.webp) | ![Technical presentation on the Transformer](./docs/assets/screenshots/preview_attention_is_all_you_need.webp) | ![Chinese breakfasts in pixel art](./docs/assets/screenshots/preview_pixel_breakfast_atlas.webp) |

<details>
<summary>Advanced features and developer guides</summary>

- [Documentation in Chinese](./docs/zh/) covers templates, animation and narration.
- [MCP server guide](./skills/ppt-master/scripts/docs/mcp_server.md) includes client configuration and available tools.
- [v1.0 release specification in Chinese](./docs/zh/v1-release-spec.md) defines the workflow and release criteria.

</details>

## Acknowledgments and license

Xiaobai PPT builds on Hugo He’s [ppt-master](https://github.com/hugohe3/ppt-master). We thank the upstream contributors for the editable PowerPoint export workflow. Both projects use the [MIT license](./LICENSE).
