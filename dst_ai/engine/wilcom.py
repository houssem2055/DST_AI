"""EMB (Wilcom) ↔ DST/PES… عبر محرك Wilcom المثبّت على جهاز المستخدم — محلياً، بلا رفع وبلا فتح نافذة.

EMB صيغة مشفّرة لا تكتبها أي مكتبة مفتوحة. لكن ملحق Wilcom لمستكشف الملفات (Wilcom Shell Extension)
يحمل محرّك التصاميم نفسه: الصنف WDCEmbEngine::Design في IMPORT.DLL يفتح أي تصميم يعرفه Wilcom
(EMB, DST, PES, …) ويحفظه بالصيغة التي يدلّ عليها امتداد الاسم.

  Design(const WideString& path)                      — ??0Design@WDCEmbEngine@@QEAA@AEBVWideString@@@Z
  Design::Save(const WideString& path, const WideString& colorway='') — ?Save@Design@...
WideString غير مُصدَّر: نستعمل دالتي البناء/الهدم الداخليتين في WDCEmbEngine.dll (إزاحتان معروفتان
لهذا الإصدار e4.2). قبل الاستدعاء نتحقق من بايتات بداية الدالتين؛ إن اختلف الإصدار نتوقف بأمان.

جُرّب: EMB → DST مطابق تماماً لنسخة DST التي صدّرها المستخدم من Wilcom (0.00 مم، نفس عدد الغرز والقص)،
و DST → EMB → DST يعيد نفس الغرز (0.000 مم). كل تحويل يعمل في عملية منفصلة حتى لا يُسقط خطأٌ
في مكتبة Wilcom البرنامجَ نفسه.
"""
import json
import os
import subprocess
import sys

BINS = [r'C:\Program Files\Wilcom\Wilcom Shell Extension\BIN',
        r'C:\Program Files\Wilcom\EmbroideryStudio_e4.2\BIN']
WS_CTOR, WS_DTOR = 0x3a760, 0x3a8a0
WS_CTOR_HEAD = bytes.fromhex('48895c2408574883ec2048c701000000')
WS_DTOR_HEAD = bytes.fromhex('488b09e9')
READ_EXT = {'.emb', '.dst', '.pes', '.jef', '.exp', '.vp3', '.hus', '.xxx', '.pec', '.sew', '.u01', '.dsb', '.dsz', '.tap', '.10o', '.ksm'}
WRITE_EXT = {'.emb', '.dst', '.pes', '.jef', '.exp', '.vp3', '.xxx', '.u01', '.tap'}


def _bin():
    for b in BINS:
        if os.path.exists(os.path.join(b, 'WDCEmbEngine.dll')) and os.path.exists(os.path.join(b, 'IMPORT.DLL')):
            return b
    return None


# ----------------------------------------------------------------------------
# العامل (يعمل داخل عملية منفصلة)
# ----------------------------------------------------------------------------
def _worker(jobs):
    import ctypes
    BIN = _bin()
    os.add_dll_directory(BIN)
    os.chdir(BIN)
    eng = ctypes.WinDLL(os.path.join(BIN, 'WDCEmbEngine.dll'))
    imp = ctypes.WinDLL(os.path.join(BIN, 'IMPORT.DLL'))
    base = eng._handle
    if ctypes.string_at(base + WS_CTOR, len(WS_CTOR_HEAD)) != WS_CTOR_HEAD or \
            ctypes.string_at(base + WS_DTOR, len(WS_DTOR_HEAD)) != WS_DTOR_HEAD:
        print(json.dumps({'fatal': 'unsupported Wilcom version (WDCEmbEngine.dll differs from e4.2)'}), flush=True)
        return
    VP = ctypes.c_void_p
    ws_ctor = ctypes.CFUNCTYPE(VP, VP, ctypes.c_wchar_p)(base + WS_CTOR)
    ws_dtor = ctypes.CFUNCTYPE(None, VP)(base + WS_DTOR)
    sym = lambda n: ctypes.cast(getattr(imp, n), VP).value
    d_ctor = ctypes.CFUNCTYPE(VP, VP, VP)(sym('??0Design@WDCEmbEngine@@QEAA@AEBVWideString@@@Z'))
    d_save = ctypes.CFUNCTYPE(None, VP, VP, VP)(sym('?Save@Design@WDCEmbEngine@@QEAAXAEBVWideString@@0@Z'))
    d_dtor = ctypes.CFUNCTYPE(None, VP)(sym('??1Design@WDCEmbEngine@@UEAA@XZ'))
    info = eng.WDCEmbEngine_GetDesignInfo
    info.restype = ctypes.c_uint32

    def wstr(s):
        buf = ctypes.create_string_buffer(64)
        ws_ctor(ctypes.addressof(buf), s)
        return buf

    first = True
    for src, dst in jobs:
        res = {'src': src, 'dst': dst}
        try:
            if first:                     # يهيّئ المحرك (خطوط، إعدادات) كما يفعل الملحق
                out = VP()
                info(ctypes.c_wchar_p(src), ctypes.byref(out))
                first = False
            if os.path.exists(dst):
                os.remove(dst)
            a, b, c = wstr(src), wstr(dst), wstr('')
            des = ctypes.create_string_buffer(0x1000)          # الصنف يحتاج 0x130 بايت
            d_ctor(ctypes.addressof(des), ctypes.addressof(a))
            d_save(ctypes.addressof(des), ctypes.addressof(b), ctypes.addressof(c))
            d_dtor(ctypes.addressof(des))
            for x in (a, b, c):
                ws_dtor(ctypes.addressof(x))
            res['ok'] = os.path.exists(dst) and os.path.getsize(dst) > 0
        except OSError as e:              # استثناء C++ من Wilcom (ملف تالف/غير مدعوم)
            res['ok'], res['error'] = False, str(e)
        print(json.dumps(res, ensure_ascii=False), flush=True)


# ----------------------------------------------------------------------------
# الواجهة
# ----------------------------------------------------------------------------
def available():
    return sys.platform == 'win32' and _bin() is not None


def convert_many(pairs, timeout_each=120):
    """pairs: [(src, dst)] — يحوّل كل ملف حسب امتداد dst. يعيد [{'src','dst','ok','error'?}].
    عند انهيار العامل نكمل من الملف التالي في عملية جديدة."""
    pairs = [(os.path.abspath(s), os.path.abspath(d)) for s, d in pairs]
    if not available():
        return [{'src': s, 'dst': d, 'ok': False, 'error': 'Wilcom غير مثبّت على هذا الجهاز'} for s, d in pairs]
    results, i = [], 0
    while i < len(pairs):
        chunk = pairs[i:i + 25]
        p = subprocess.run([sys.executable, '-I', os.path.abspath(__file__), '--worker'],
                           input=json.dumps(chunk), capture_output=True, text=True, encoding='utf-8',
                           timeout=timeout_each * len(chunk))
        got = []
        for line in p.stdout.splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if 'fatal' in r:
                return results + [{'src': s, 'dst': d, 'ok': False, 'error': r['fatal']} for s, d in pairs[i:]]
            got.append(r)
        results += got
        i += len(got)
        if len(got) < len(chunk):          # انهار على الملف التالي: نسجّله ونتخطاه
            s, d = pairs[i]
            results.append({'src': s, 'dst': d, 'ok': False, 'error': 'Wilcom crashed on this file (%s)' % p.returncode})
            i += 1
    return results


def _ascii_safe(pairs):
    """محرك Wilcom ينهار مع الأسماء العربية: ننسخ المصدر لاسم لاتيني مؤقت ونكتب الناتج هناك ثم ننقله."""
    import shutil
    import tempfile
    tmpdir, plan = None, []
    for k, (s, d) in enumerate(pairs):
        if (s + d).isascii():
            plan.append((s, d, None))
            continue
        tmpdir = tmpdir or tempfile.mkdtemp(prefix='dstai_wilcom_')
        ts = os.path.join(tmpdir, 'in%d%s' % (k, os.path.splitext(s)[1]))
        td = os.path.join(tmpdir, 'out%d%s' % (k, os.path.splitext(d)[1]))
        if tmpdir.isascii():
            shutil.copyfile(s, ts)
            plan.append((ts, td, d))
        else:
            plan.append((s, d, None))
    return plan, tmpdir


def convert(src, dst):
    return convert_many([(src, dst)])[0]


_convert_many_raw = convert_many


def convert_many(pairs, timeout_each=120):      # noqa: F811 — يلفّ الأصلية بمعالجة الأسماء العربية
    import shutil
    pairs = [(os.path.abspath(s), os.path.abspath(d)) for s, d in pairs]
    plan, tmpdir = _ascii_safe(pairs)
    res = _convert_many_raw([(s, d) for s, d, _ in plan], timeout_each)
    out = []
    for (s0, d0), (s, d, final), r in zip(pairs, plan, res):
        if final and r.get('ok'):
            shutil.move(d, final)
        out.append(dict(r, src=s0, dst=d0))
    if tmpdir:
        shutil.rmtree(tmpdir, ignore_errors=True)
    return out


def load(path):
    """يقرأ أي تصميم يعرفه Wilcom (EMB…) كـ Pattern عبر DST مؤقت."""
    import tempfile
    from dst_ai.engine import embroidery_engine as eng
    tmp = os.path.join(tempfile.mkdtemp(prefix='dstai_emb_'), 'design.dst')
    r = convert(path, tmp)
    if not r.get('ok'):
        raise IOError('تعذّر فتح %s عبر Wilcom: %s' % (path, r.get('error')))
    pat = eng.read_dst_fast(tmp)
    try:
        os.remove(tmp)
        os.rmdir(os.path.dirname(tmp))
    except OSError:
        pass
    return pat


def save_emb(pat, path, label='DESIGN'):
    """يكتب EMB حقيقياً: DST مؤقت ثم Wilcom يحفظه EMB. يعيد نتيجة التحويل."""
    import tempfile
    from dst_ai.engine import embroidery_engine as eng
    tmp = os.path.join(tempfile.mkdtemp(prefix='dstai_emb_'), 'design.dst')
    eng.write_dst(pat, tmp, label=label)
    r = convert(tmp, path)
    try:
        os.remove(tmp)
        os.rmdir(os.path.dirname(tmp))
    except OSError:
        pass
    return r


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--worker':
        _worker(json.loads(sys.stdin.read()))
    elif len(sys.argv) == 3:
        print(json.dumps(convert(sys.argv[1], sys.argv[2]), ensure_ascii=False))
    else:
        print('usage: python -m dst_ai.engine.wilcom <in.emb|in.dst> <out.dst|out.emb|out.pes>')
