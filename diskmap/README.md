# DiskMap

[中文说明](#中文说明) · MIT · Python 3.12+ · Windows tested

Build a searchable, offline HTML report for one directory. Explore folder sizes, recent changes, file types and optional duplicate groups. The UI is in Chinese. The scanner never deletes files.

## Quick start

Download the source, extract it and open a terminal in the project folder. Only the Python standard library is needed. Try the included source files first.

```sh
python diskmap.py . --min-mib 0 --duplicates --output diskmap.html
python -m unittest -v
```

Open diskmap.html in a browser. Replace the dot with a quoted folder path for your own scan. Choose a fresh output name on each run, preferably outside the scanned folder. Existing reports are never overwritten.

- The default 10 MiB threshold affects the file list and duplicate checks. Directory totals include smaller files.
- With --duplicates, only nonempty files with matching sizes and a single hard link are hashed with SHA-256. Matching content does not establish that a file is safe to remove.
- Totals use logical sizes per path. The header also shows volume capacity. Links, Windows reparse points and offline files are skipped. Review read errors before interpreting totals.
- The HTML embeds paths and metadata. Keep it private. Scanning large trees needs memory proportional to the number of folders and listed files.

## 中文说明

解压后进入项目目录，安装 Python 3.12 或更高版本，无需第三方依赖。可先运行上面的示例，再用自己的目录替换点号。下例只列出至少 20 MiB 的文件。

```powershell
python diskmap.py ".\samples" --min-mib 20 --duplicates --output diskmap-samples.html
```

请先准备 samples 文件夹。双击生成的网页，点击目录逐层浏览，或搜索文件名。查重默认关闭，启用后仅比较达到阈值、非空、大小相同且没有多重硬链接的文件。内容相同的文件可能各有用途，程序不会删除文件。

目录总量按路径累计逻辑大小，包含小文件。磁盘容量反映整个分区。链接、离线文件及无权限读取的内容可能使统计不完整。报告内含路径，请勿上传。重复运行请换用新的报告名。
