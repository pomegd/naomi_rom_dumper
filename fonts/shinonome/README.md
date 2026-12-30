# 東雲フォント 0.9.11p1

BIOS と Dumper の英数字表示に、[東雲フォント公式サイト](http://openlab.ring.gr.jp/efont/shinonome/)で配布されている東雲ゴシック半角 8×16 ドットを使用しています。

同梱の LICENSE では Public Domain として提供され、改造、形式変換、組み込み、再配布が認められている。

[`common/font.py`](../../common/font.py) は印字可能 ASCII の95文字を使う。JIS X 0201 と ASCII で異なる
0x5C と 0x7E は独自のバックスラッシュとチルダに置き換える。BDF 原本は変更しない。
