# power_export

江苏电力交易平台数据批量导出工具。基于 [Playwright](https://playwright.dev/) 驱动 Microsoft Edge，自动完成"选择日期 → 查询 → 导出"流程，按日期范围批量下载业务数据。

## 功能

- 复用本地 Edge 用户配置目录，登录状态可以保留
- 自动定位目标业务 iframe 并等待页面加载完成
- 自动操作 Element UI 日期选择器，逐日设置日期
- 自动点击"查询"并等待表格结果加载
- 自动点击"导出"并保存下载文件
- 单日失败自动重试（默认最多 2 次）
- 结束后输出成功 / 失败日期统计

## 环境要求

- Windows
- Python 3.8+
- Microsoft Edge
- 已安装 Playwright：

```bash
pip install -r requirements.txt
```

如果提示找不到浏览器，可以安装 Playwright 自带的 Chromium（本程序使用系统 Edge 时通常不需要）：

```bash
playwright install chromium
```

## 使用

1. 修改 [batch_export.py](batch_export.py) 顶部的配置：

   | 配置项 | 说明 |
   | --- | --- |
   | `PROGRAM_NAME` | 业务名称，同时用于生成导出文件名，例如 `短期系统负荷预测` |
   | `PROFILE_DIR` | Edge 用户配置目录 |
   | `START_URL` | 平台入口地址，默认 `https://www.jspec.com.cn/#/dashboard` |
   | `TARGET_KEYWORD` | 目标 iframe 的 URL 关键词，例如 `spotUnitShortSystemLoadForecast` |
   | `START_DATE` / `END_DATE` | 导出日期范围，格式 `YYYY-MM-DD` |
   | `DOWNLOAD_DIR` | 文件下载目录 |
   | `FRAME_TIMEOUT` 等 | 各步骤等待超时时间（秒） |

2. 运行程序：

```bash
python batch_export.py
```

3. 程序启动 Edge 后会打开平台首页，请在弹出的 Edge 中手动进入对应业务页面：

   ```
   江苏省内现货 → 事前信息披露 → 短期系统负荷预测
   ```

   程序检测到目标业务 iframe 和页面元素后会自动开始逐日导出，无需按 Enter。

4. 导出文件保存在 `DOWNLOAD_DIR` 下，命名格式为：

   ```
   {PROGRAM_NAME}_{YYYY-MM-DD}.xls
   ```

## 切换其他业务数据

只改配置即可复用，例如：

```python
PROGRAM_NAME = "统调风光功率预测"
TARGET_KEYWORD = "对应业务 iframe URL 中的关键词"
```

## 文件说明

- [batch_export.py](batch_export.py)：批量导出主程序
- [test.py](test.py)：单日导出调试脚本，用于排查页面元素和日期选择器问题

## 注意事项

- 本工具仅用于自动操作你有权限访问的平台页面，请遵守平台使用条款。
- 需要登录的平台请在 Edge 配置目录中保持有效登录状态。
- `edge_profile/`、`downloads/`、`__pycache__/` 等运行时目录已加入 `.gitignore`，不会被提交。
