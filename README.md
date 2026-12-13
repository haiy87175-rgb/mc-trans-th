# DiskMap & File Desk

两个在本机运行的文件管理工具。使用 Python 3.12 或更高版本，无需安装第三方依赖。已在 Windows 测试。

| 工具 | 用途 | 从仓库根目录运行 |
| --- | --- | --- |
| [DiskMap](./diskmap/README.md) | 查看目录大小、文件类型，按需比对重复文件 | `python diskmap/diskmap.py . --min-mib 0 --duplicates --output diskmap.html` |
| [File Desk](./file-desk/README.md) | 搜索文件、收藏资料、记录待办和随记 | `python file-desk/server.py .` |

双击生成的 diskmap.html 查看报告。File Desk 完成索引后，请打开终端中的本机地址。报告和索引可能包含私人路径，请勿上传。

## English

Two local utilities for Python 3.12+ using only the standard library. Tested on Windows. Both interfaces are in Chinese.

- [DiskMap](./diskmap/README.md) builds an offline storage report with optional SHA-256 duplicate detection.
- [File Desk](./file-desk/README.md) serves a local dashboard for filename search, favorites, tasks and notes.

Run the commands above from the repository root. Open diskmap.html locally or follow the loopback URL printed by File Desk. Keep generated reports and indexes private.

## Tests / 测试

```sh
cd diskmap
python -m unittest -v
cd ../file-desk
python -m unittest -v
```

## License / 许可

MIT · [DiskMap](./diskmap/LICENSE) · [File Desk](./file-desk/LICENSE)
