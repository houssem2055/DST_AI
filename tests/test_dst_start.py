# -*- coding: utf-8 -*-
"""ملف يبدأ بغرزة بعيدة عن المركز: الانتقال إلى البداية يُكتب قفزات لا غرزاً."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dst_ai.engine import embroidery_engine as E, precision

p = E.Pattern()
p.colors = ['#000000']
p.cmds = [('S', 200.0, 500.0), ('S', 203.0, 500.0), ('S', 203.0, 503.0), ('J', -200.0, -500.0),
          ('S', -200.0, -500.0), ('S', -197.0, -500.0), ('E',)]
with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, 't.dst')
    E.write_dst(p, path)
    r = precision.verify(p, path)
assert r['ok'], r['message']
print('OK: 1/1')
