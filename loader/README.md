# NAOMI ROM Dumper の起動処理

SDRAM と映像出力を初期化し、Maple の内蔵 MIE を識別します。最初の正常応答で Dumper を SDRAM にコピーして起動します。ビルド手順は [README](../README.md) を参照してください。

ハードウェア調査では [Guimli/NaomiDIAG](https://github.com/Guimli/NaomiDIAG)
の起動命令列（src/crt0.S）、映像・バス設定（src/pvr.c、hw.h）、SDRAM
初期化（src/sdram.c）、Maple と MIE（src/maple.c、src/mie_prog.z80）を参照した。

## 出典と変更内容

[NaomiDIAG 参照版](https://github.com/Guimli/NaomiDIAG/tree/5975477dbd97e4a3100e23db0ced097b1f6e2963) の原著作者は各自の著作権を保持します。

Copyright (c) 2026 pomegd（本プロジェクトの自作部分・変更部分）

変更者は pomegd、変更日は 2026 年 12 月 30 日です。NAOMI 1 用に Python で SH-4 命令を生成し、MIE の処理を接続確認に絞りました。初期化後は SDRAM 上の Dumper を直接起動します。

[GPLv3](../licenses/GPL-3.0.txt) に従って改変・再配布できます。適用法令で認められる範囲で無保証です。[出典・変更表示の全文](../licenses/NaomiDIAG.txt)も参照してください。
