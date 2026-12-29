# MegaQuery 离线回归测试

需要 Python 3、Playwright 和 Chromium。测试使用独立浏览器上下文、模拟存档和拦截请求的空白页面，不需要登录游戏。

在仓库根目录运行

```bash
python -B -m unittest discover -s tests -v
```

默认跳过附件对照。要同时验证 0.6.354 动态引擎，请把 `POKECATCH_SOURCE` 设为含有 `files` 数组的游戏源码导出文件路径。

```bash
POKECATCH_SOURCE="/path/to/PokeCatch最新源码 (1).txt" python -B -m unittest discover -s tests -v
```

对照测试先核验游戏构建的 SHA-256，再比较两套引擎的关键层调配、配队复算及未来 12 趟的逐层掉落。升级游戏时应先核对新版本源码与规则，再更新构建标识、内置引擎和相应用例。

`harness.js` 仅供测试使用。安装脚本时只需 `mega_query.user.js`。

无浏览器时可运行 Node 状态回归：`node tests/test_offline_flow.js`。覆盖退出后自动预测、首页加载中间态、存档变化、缓存输入指纹与默认 Tab。
