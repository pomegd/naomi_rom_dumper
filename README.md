# NAOMI ROM Dumper

SEGA NAOMI 1 用の ROM カートリッジダンプツールです。Maple と RP2040 を経由して Windows PC に保存します。

# 注意
本ツールの使用により生じたデータの破損等について、一切の責任を負いかねます。自己責任にてご利用ください。
本ツールは個人によるアーカイブ目的の技術ツールであり、Dump したデータそのものに権利を付与するものではありません。Dumpしたデータは各社の著作物です。ユーザーによる違法な配布や利用を推奨・助長するものではなく、抽出したデータの取り扱いについてはユーザー自身の責任で適用される法令を遵守してください。
本プロジェクトはSEGAとは一切関係なく、公式の支援・承認・関連を受けたものではありません。


## 使い方

![NAOMI ROM Dumper の転送画面（Marvel vs. Capcom 2、4 MiB ブロックの 75% を転送済み）](docs/m192.png)

専用 BIOS で電源を入れると、自動でダンプ待機画面に進みます。配布版を使う場合はビルド不要です。

### 動作環境

- Windows PC
- Python 3.10 以上（Tkinter を含む）
- pyserial

Windows 11（64 ビット）で PC Receiver の GUI 起動を確認しています。

### 初回の準備

`naomi_rom_dumper_0.9.0.zip` を書き込み可能な場所に展開します。`Start.cmd` と `GUI` フォルダーは同じ階層に置いてください。

1. ROM ライターで空の M27C160 に `BIOS/27C160/naomi1-rom.bin`（2 MiB）を先頭からバイト入れ替えなしで書き込み、Verify します。512 KiB 単位で書き込む場合は、同梱の `README.txt` を参照してください。純正 BIOS は保管してください。
2. コマンドプロンプトで `py -3 -m pip install pyserial` を実行します。`py` が使えない場合は `python -m pip install pyserial` を使います。
3. RP2040 ボードの BOOT / BOOTSEL を押しながら PC に USB 接続し、表示された `RPI-RP2` ドライブに `RP2040/naomi_bridge_auto.uf2` をコピーします。書き込み後に自動で再起動します。
4. **NAOMI の電源を切り、RP2040 の USB ケーブルを抜いてから**、BIOS とカートリッジを取り付け、次のとおり配線します。

| RP2040 | NAOMI 1 |
| --- | --- |
| GP10 | CN6 6 番ピン（Maple Port A） |
| GP11 | CN6 7 番ピン（Maple Port A） |
| GND | 共通 GND |

### ダンプする

1. RP2040 を PC に USB 接続し、`Start.cmd` をダブルクリックして PC Receiver を起動します。
2. COM ポートを選んで **「USB テスト」** を押し、ログに `GP10 / GP11` と `CRC32 一致` が表示されることを確認します。ポートが一覧にない場合は「再検索」を押します。
3. NAOMI を起動します。ボタン操作は不要です。
4. 本体に `RP2040 ready / Start PC receive` と表示されたら、PC で保存先を確認し、**「自動判定・保存」** を押します。事前に「ヘッダー受信」を押す必要はありません。
5. PC のログに保存結果が表示されるまで、電源やケーブルを抜かずに待ちます。128 MiB の所要時間は約 10 分です。

### 保存結果を確認する

標準の保存先は `Start.cmd` と同じ階層の `dumps/` です。PC Receiver のログで各 ROM の CRC32・SHA-1 と照合本数を確認できます。

| 本体の表示 | 確認すること |
| --- | --- |
| `Dump complete` | ゲーム ROM の保存と照合が完了しました。 |
| `Partial dump / Check PC` | PC のログで不一致や追加取得が必要な IC を確認してください。 |
| `Selected ranges saved` | 指定範囲を連結保存しました。自動分割されなかった場合は「IC 別出力」で `packed.bin` を含む保存フォルダーを選びます。 |
| `4 MiB saved / Check PC` | 先頭 4 MiB のみ保存しました。全体を取得する場合は PC の案内で取得範囲を確認してください。 |

先頭 ROM でタイトルを特定できない場合は、PC の案内に従って取得範囲を確認します。連結保存後に MAME の ROM 定義と照合し、全 IC の配置が一意に決まれば自動分割します。

- **M4 基板**の PIC（IC3）は取得・照合の対象外です。必要な場合は別途取得してください。
- **Melty Blood Actress Again Version A（Rev A）** では IC8 の先頭 4 MiB を追加取得します。PC の案内に従い、必ず電源を切ってから JP2 を切り替えてください。再起動後、「自動判定・保存」をもう一度押します。

## BIOS のビルド

Windows と Python 3.12 で確認しています。リポジトリのルートで次のコマンドを実行してください。Dumper もソースから生成するため、配布 ZIP は不要です。

```powershell
python -m pip install -r requirements.txt
python -m bios
Get-FileHash build/rom_dumper/naomi1-rom.bin
```

`build/rom_dumper/` に M27C160 用の `naomi1-rom.bin`（2 MiB）と、バンク別の `bank0.bin` ～ `bank3.bin`（各 512 KiB）が生成されます。配布版と同じ BIOS ができたかどうかは、次の SHA-256 で確認できます。

```text
745954eebdf4a6e13bd39d7a5f6e40bf8084aacce8796d81db709355d18ea81a
```

## MAME の ROM 定義

PC Receiver の `GUI/config/mame_naomi.json` は、MAME 0.289 の `-listxml` 出力から NAOMI カートリッジの定義を抽出・整形したものです。

同じ定義表を再生成するには、リポジトリのルートで [生成スクリプト](tools/mame_catalog.py) に MAME 0.289 の実行ファイルを指定します。ゲーム ROM は不要です。

```powershell
python tools/mame_catalog.py "MAME のフォルダー/mame.exe"
```

出力先は `build/mame_naomi.json` です。

## 謝辞

NAOMI ROM Dumper の開発にあたり、以下のプロジェクトの作者・貢献者の皆さまに感謝します。

- [NaomiDIAG](https://github.com/Guimli/NaomiDIAG) — NAOMI の起動処理、映像出力、SDRAM の初期化、Maple 通信、MIE によるボタン入力の実装を参考にしました。
- [MAME 0.289（mame0289）](https://github.com/mamedev/mame/tree/mame0289) — NAOMI の ROM 定義を、タイトルの判定、IC ごとのファイル分割、CRC32・SHA-1 の照合に使用しています。
- [東雲フォント](fonts/shinonome/README.md) — BIOS と Dumper の英数字表示に、東雲ゴシックの半角 8×16 ドットフォントを使用しています。
- [DreamPicoPort](https://github.com/OrangeFox86/DreamPicoPort) — RP2040 ブリッジの Maple 通信に、MapleBus と送受信用の PIO プログラムを使用しています。
- [Raspberry Pi Pico SDK](https://github.com/raspberrypi/pico-sdk)・[TinyUSB](https://github.com/hathach/tinyusb) — RP2040 の制御と USB 通信に使用しています。
- [pySerial](https://github.com/pyserial/pyserial)・[Pillow](https://github.com/python-pillow/Pillow) — それぞれ PC Receiver のシリアル通信と BIOS の画面生成に使用しています。

## クレジット
- [@pomegd](https://x.com/pomegd)

## 構成とライセンス

NAOMI ROM Dumper の自作部分（`bios/`、`loader/`、`apps/`、`common/`、`tools/`）には [GNU GPLv3](licenses/GPL-3.0.txt) を適用します。第三者のコードやフォントには、それぞれの配布条件が適用されます。

| 構成要素 | 内容・ライセンス情報 |
| --- | --- |
| `bios/`・[`loader/`](loader/README.md) | 本体を初期化し、内蔵 Dumper を起動します。[NaomiDIAG の出典・変更内容・無保証の表示](licenses/NaomiDIAG.txt)を収録しています。 |
| [`apps/rom_dumper/`](apps/rom_dumper/) | カートリッジを読み出すアプリです。 |
| [東雲フォント](fonts/shinonome/README.md) | Public Domain として提供されています。[配布条件](fonts/shinonome/LICENSE)・[作者一覧](fonts/shinonome/AUTHORS)も収録しています。 |
| RP2040 ブリッジ | DreamPicoPort 由来の MapleBus と PIO プログラムには [MIT ライセンス](licenses/DreamPicoPort.txt) が適用されます。[Pico SDK](licenses/PicoSDK.txt)・[TinyUSB](licenses/TinyUSB.txt)・[ランタイム等の表示](licenses/RP2040-Notices.txt)も収録しています。 |
| PC Receiver | 配布 ZIP の `GUI/` に Python スクリプトと ROM 定義表を収録しています。 |
| MAME の ROM 定義 | 元の [sega/naomi.cpp](https://github.com/mamedev/mame/blob/mame0289/src/mame/sega/naomi.cpp) は [LGPL-2.1-or-later](licenses/LGPL-2.1.txt) です。元の定義に由来する著作権保護対象の部分には、この条件が適用されます。[著作権表示と出典](licenses/MAME.txt)も参照してください。 |

配布 ZIP の `licenses/` にも各ライセンスと著作権表示を収録しています。GPLv3 の対象部分は、適用法令で認められる範囲で無保証です。
