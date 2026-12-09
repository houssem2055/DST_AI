# -*- coding: utf-8 -*-
"""
تثبيت مهارة dst-designer وخادم MCP في وكلاء الذكاء الاصطناعي الموجودين على الجهاز:
Claude Code, Codex, Antigravity (Gemini), opencode, Hermes Agent.

    python agents/install_agents.py            # المهارة فقط (آمن، لا يعدّل أي إعداد)
    python agents/install_agents.py --mcp      # + تسجيل خادم MCP (نسخة احتياطية .bak لكل ملف يُعدّل)
    python agents/install_agents.py --print    # يطبع الإعدادات فقط بدون تنفيذ
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKILL = os.path.join(HERE, 'skills', 'dst-designer')
SERVER = os.path.join(ROOT, 'mcp_server.py').replace('\\', '/')
PY = sys.executable.replace('\\', '/')
H = os.path.expanduser('~')
HERMES_HOME = os.environ.get('HERMES_HOME') or next(
    (d for d in (os.path.join(H, '.hermes'), os.path.join(os.environ.get('LOCALAPPDATA', H), 'hermes')) if os.path.isdir(d)),
    os.path.join(H, '.hermes'))

AGENTS = {
    # الاسم: (مجلد يدل على وجود الوكيل، مجلد المهارات)
    'claude': (os.path.join(H, '.claude'), os.path.join(H, '.claude', 'skills')),
    'codex': (os.path.join(H, '.codex'), os.path.join(H, '.codex', 'skills')),
    'antigravity': (os.path.join(H, '.gemini'), os.path.join(H, '.gemini', 'config', 'skills')),
    'opencode': (os.path.join(H, '.config', 'opencode'), os.path.join(H, '.config', 'opencode', 'skills')),
    'hermes': (HERMES_HOME, os.path.join(HERMES_HOME, 'skills', 'creative')),
}


def backup(path):
    if os.path.exists(path):
        shutil.copy2(path, path + '.bak')


def install_skill(name, skills_dir):
    dst = os.path.join(skills_dir, 'dst-designer')
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(SKILL, dst)
    return dst


def mcp_json_entry():
    return {'command': PY, 'args': [SERVER]}


def mcp_codex(apply):
    snippet = '\n[mcp_servers.dst-ai]\ncommand = "%s"\nargs = ["%s"]\n' % (PY, SERVER)
    cfg = os.path.join(H, '.codex', 'config.toml')
    if not apply:
        return 'Codex (%s):%s' % (cfg, snippet)
    text = open(cfg, encoding='utf-8').read() if os.path.exists(cfg) else ''
    if '[mcp_servers.dst-ai]' in text:
        return 'Codex: already registered'
    backup(cfg)
    with open(cfg, 'a', encoding='utf-8') as f:
        f.write(snippet)
    return 'Codex: added to %s' % cfg


def _merge_json(path, key, name, entry, apply):
    if not apply:
        return '%s → "%s": {"%s": %s}' % (path, key, name, json.dumps(entry))
    data = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        backup(path)
    data.setdefault(key, {})[name] = entry
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return 'added to %s' % path


def mcp_antigravity(apply):
    return 'Antigravity: ' + _merge_json(os.path.join(H, '.gemini', 'config', 'mcp_config.json'), 'mcpServers', 'dst-ai',
                                         mcp_json_entry(), apply)


def mcp_opencode(apply):
    return 'opencode: ' + _merge_json(os.path.join(H, '.config', 'opencode', 'opencode.json'), 'mcp', 'dst-ai',
                                      {'type': 'local', 'command': [PY, SERVER], 'enabled': True}, apply)


def mcp_claude(apply):
    cmd = ['claude', 'mcp', 'add', '-s', 'user', 'dst-ai', '--', PY, SERVER]
    if apply and shutil.which('claude'):
        r = subprocess.run(cmd, capture_output=True, text=True)
        return 'Claude Code: ' + (r.stdout or r.stderr).strip()
    return 'Claude Code: ' + ' '.join('"%s"' % c if ' ' in c else c for c in cmd)


def mcp_hermes(apply):
    exe = shutil.which('hermes') or os.path.join(HERMES_HOME, 'bin', 'hermes.exe')
    if apply and os.path.exists(exe):
        r = subprocess.run([exe, 'mcp', 'add', 'dst-ai', '--command', PY, '--args', SERVER],
                           input='y\ny\n', capture_output=True, text=True, timeout=120)
        return 'Hermes: ' + ((r.stdout or '') + (r.stderr or '')).strip()[-300:]
    return ('Hermes: run `hermes mcp add` and use command "%s" with args ["%s"], '
            'or in %s/config.yaml:\n  mcp_servers:\n    dst-ai:\n      command: "%s"\n      args: ["%s"]'
            % (PY, SERVER, HERMES_HOME, PY, SERVER))


MCP = {'claude': mcp_claude, 'codex': mcp_codex, 'antigravity': mcp_antigravity, 'opencode': mcp_opencode, 'hermes': mcp_hermes}


def main():
    do_mcp, only_print = '--mcp' in sys.argv, '--print' in sys.argv
    for name, (marker, skills_dir) in AGENTS.items():
        present = os.path.exists(marker)
        if not present and not only_print:
            print('- %-11s not installed, skipped' % name)
            continue
        if only_print:
            print('- %-11s skill → %s' % (name, skills_dir))
        else:
            print('- %-11s skill installed → %s' % (name, install_skill(name, skills_dir)))
        if do_mcp or only_print:
            print('  ' + MCP[name](apply=do_mcp and not only_print))


if __name__ == '__main__':
    main()
