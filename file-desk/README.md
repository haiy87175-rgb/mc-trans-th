# File Desk

[中文说明](#中文说明) · MIT · Python 3.12+ · Windows

Search filenames and paths across selected folders, filter by type, mark favorites and keep project notes and tasks. A local Python server serves the Chinese interface on 127.0.0.1. No cloud service or external package is required.

## Quick start

Extract the source and open a terminal in this directory. Try indexing the source folder first, or substitute one or more non-overlapping folders.

```powershell
python server.py . --port 8766
```

Open http://127.0.0.1:8766 after the initial scan. Search for server.py, click 更新索引 to refresh, and stop the process with Ctrl+C. Use a different port if needed. Run tests with `python -m unittest -v`.

- Each set of folders gets a separate SQLite database under ~/.file-desk. Use --storage to choose a private location outside all indexed folders.
- The database stores paths, metadata, notes and favorites in plain text. Local programs can access the unauthenticated loopback API. Use on a trusted personal machine only and never forward the port.
- Search uses paths, not file contents. Links and common dependency folders are skipped. A scan with read errors preserves old entries. Explorer integration requires Windows.

## 中文说明

安装 Python 3.12 或以上版本，解压源码并在项目目录打开 PowerShell。无需安装第三方包。上面的示例会索引项目自身。也可按下例创建两个示例目录并启动服务。

```powershell
mkdir DemoA, DemoB
"hello" | Set-Content DemoA/notes.txt
python server.py DemoA DemoB --port 8766
```

首次扫描完成后打开终端显示的网址，搜索 notes，尝试收藏或定位文件。首页只显示非空目录。新增文件后点击“更新索引”，结束时按 Ctrl+C。可运行 `python -m unittest -v` 测试。

目录不能互相嵌套。每组目录单独保存索引、随记和收藏，默认位于用户目录下的 .file-desk。可用 --storage 指定索引范围以外的存储位置。数据库为明文，仅在可信个人电脑使用，切勿共享数据库或转发端口。若扫描出现读写错误，列表可能保留旧记录。
