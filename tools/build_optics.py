#!/usr/bin/env python3
"""Build optics-data.js: which optics (transceivers and DAC cables) each hardware model supports.

Sources (public Fortinet documents, no pricing):
  - FortiGate / FortiWiFi: the "Ordering Information" section of each datasheet, plus the
    structured port list, from https://github.com/jclark1978/ds-grabber (refreshed weekly).
  - FortiSwitch: Fortinet's "FortiSwitch-Compatible Transceivers" matrix.

Usage:
  pip install pdfplumber
  python3 tools/build_optics.py [--dsgrabber PATH] [--matrix PATH_OR_URL]
Without --dsgrabber the repo is cloned into a temporary folder.
"""
import argparse, datetime, json, os, re, subprocess, sys, tempfile, urllib.request
import pdfplumber

MATRIX_URL = ('https://fortinetweb.s3.amazonaws.com/docs.fortinet.com/v2/attachments/'
              '57f13225-00a1-11ee-8e6d-fa163e15d75b/FortiSwitch-Compatible-Transceivers.pdf')
AX_MATRIX_URL = ('https://fortinetweb.s3.amazonaws.com/docs.fortinet.com/v2/attachments/'
                 '6af2640d-da10-11f0-8b43-d2943efe5b2f/FortiSwitch-AX-Compatible-Transceivers.pdf')
DSG_REPO = 'https://github.com/jclark1978/ds-grabber.git'
OPTIC = re.compile(r'(?:FN|FS|FG|FR|SP)-(?:TRAN|CABLE)-[A-Z0-9+\-]*[A-Z0-9+]')

def clean_optic(s):
    s = re.split(r'FTL[A-Z0-9]', s)[0]          # matrix headers glue the vendor part number on
    return s.rstrip('-')

def norm(sku):
    """Model key shared with index.html (keep the two in step)."""
    s = sku.upper().strip()
    s = re.sub(r'-BDL-.*$', '', s)
    s = re.sub(r'-LENC$', '', s)
    s = re.sub(r'^FS-SASE-', 'FS-', s)
    s = re.sub(r'-(F2B|B2F)$', '', s)                  # airflow variants
    if s.startswith(('FWF-', 'FAP-')): s = re.sub(r'-[A-Z]$', '', s)   # regional radio variants
    prev = None
    while prev != s:
        prev = s; s = re.sub(r'-(DC|AC|NEBS)$', '', s)
    s = re.sub(r'^(FG-7\d{3}[EF])-2$', r'\1', s)
    return s

def expand_model_id(mid):
    """'FG-50G-SFP-POE/FG-51G-SFP-POE', 'FG-4201F/-DC', 'FG-50G/51G', 'FG-1800F_-DC' -> keys."""
    mid = mid.replace('_', '/').replace('(', '').replace(')', '')
    parts = [p.strip() for p in mid.split('/') if p.strip()]
    if not parts: return []
    first = parts[0]; pre = first.split('-')[0]; out = [first]
    for p in parts[1:]:
        if p.startswith('-'): out.append(first + p)
        elif re.match(r'^[A-Z]{2,4}-', p): out.append(p)
        else: out.append(pre + '-' + p)
    return sorted({norm(x) for x in out})

PORT_CLASSES = [('QSFP-DD', r'QSFP-?DD'), ('QSFP56', r'QSFP56'), ('QSFP28', r'QSFP28'), ('QSFP+', r'QSFP\+'),
                ('SFP56', r'(?<!Q)SFP56'), ('SFP28', r'(?<!Q)SFP28'), ('SFP+', r'(?<!Q)SFP\+|SFP/\+'), ('SFP', r'(?<!Q)SFP(?![+\d])')]
def port_classes(interfaces):
    found = set()
    for i in interfaces or []:
        if not i.get('count'): continue
        for k, rx in PORT_CLASSES:
            if re.search(rx, i.get('type', ''), re.I): found.add(k)
    return sorted(found)

def port_groups(interfaces):
    """[[count, [classes]], ...] for the optic-capable ports, e.g. [[8, ['SFP']], [4, ['SFP+']]]."""
    out = []
    for i in interfaces or []:
        n = i.get('count') or 0
        if not n: continue
        cls = [k for k, rx in PORT_CLASSES if re.search(rx, i.get('type', ''), re.I)]
        if cls: out.append([n, cls])
    return out

def ordering_optics(pdf_path):
    try:
        t = '\n'.join((p.extract_text() or '') for p in pdfplumber.open(pdf_path).pages)
    except Exception as e:
        print('  ! could not read', os.path.basename(pdf_path), e, file=sys.stderr); return [], []
    i = t.lower().rfind('ordering information')
    o = t[i:] if i >= 0 else ''
    hw = sorted(set(re.findall(r'\b(?:FG|FWF|FGR|FWR|FIM|FPM)-[A-Z0-9][A-Z0-9\-]*', o)))
    return sorted({clean_optic(x) for x in OPTIC.findall(o)}), hw

def fortiswitch_matrix(path):
    pdf = pdfplumber.open(path); out = {}
    for p in pdf.pages:
        lines = {}
        for c in p.chars:
            if not c['upright']: lines.setdefault(round(c['x0']), []).append(c)
        cells = []
        for x, cs in sorted(lines.items()):
            t = ''.join(c['text'] for c in sorted(cs, key=lambda c: -c['top'])).replace(' ', '')
            if re.match(r'(FN|FS|FG|FR|SP)-', t) or not cells: cells.append([x, t])
            elif x - cells[-1][0] < 30 and not re.fullmatch(r'[\d./G]+(Mb)?\d?', t):
                cells[-1][1] += t if cells[-1][1].endswith(('-', '/')) else '/' + t
        cells = [(x, [clean_optic(s) for s in OPTIC.findall(t)]) for x, t in cells]
        cells = [c for c in cells if c[1]]
        if not cells: continue
        for w in p.extract_words():
            if not (re.fullmatch(r'FS[RW]?-[A-Z0-9\-]+', w['text']) and w['x0'] < 140): continue
            for c in p.chars:
                if c['upright'] and c['text'] == '' and abs(c['top'] - w['top']) < 3:
                    left = [cell for cell in cells if cell[0] <= c['x0'] + 2]
                    if left: out.setdefault(norm(w['text']), set()).update(max(left, key=lambda z: z[0])[1])
    return {k: sorted(v) for k, v in out.items()}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dsgrabber'); ap.add_argument('--matrix', default=MATRIX_URL); ap.add_argument('--ax-matrix', default=AX_MATRIX_URL)
    ap.add_argument('--out', default=os.path.join(os.path.dirname(__file__), '..', 'optics-data.js'))
    a = ap.parse_args()
    tmp = tempfile.mkdtemp()
    dsg = a.dsgrabber
    if not dsg:
        dsg = os.path.join(tmp, 'ds-grabber'); subprocess.run(['git', 'clone', '-q', '--depth', '1', DSG_REPO, dsg], check=True)
    dsg_rev = subprocess.run(['git', '-C', dsg, 'log', '-1', '--format=%h %cs'], capture_output=True, text=True).stdout.strip()
    matrix = a.matrix
    if matrix.startswith('http'):
        matrix = os.path.join(tmp, 'fsw.pdf'); urllib.request.urlretrieve(a.matrix, matrix)
    mdate = (pdfplumber.open(matrix).metadata.get('ModDate') or '')[2:10]
    ax = a.ax_matrix
    if ax.startswith('http'):
        ax = os.path.join(tmp, 'fsw-ax.pdf'); urllib.request.urlretrieve(a.ax_matrix, ax)
    axdate = (pdfplumber.open(ax).metadata.get('ModDate') or '')[2:10]

    lists, list_ix = [], {}
    def lid(skus):
        key = tuple(skus)
        if key not in list_ix: list_ix[key] = len(lists); lists.append(list(key))
        return list_ix[key]
    models, docs = {}, {}

    # FortiGate / FortiWiFi from datasheets
    meta = json.load(open(os.path.join(dsg, 'data', 'models.json')))['models']
    ds_dir = os.path.join(dsg, 'datasheets'); per_doc = {}
    for f in sorted(os.listdir(ds_dir)):
        if f.endswith('.pdf'): per_doc[f] = ordering_optics(os.path.join(ds_dir, f))
    titles = {m['source']['file']: (m['source'].get('title') or m['source']['file'], m['source'].get('url')) for m in meta}
    def doc_id(f):
        if f not in docs: t, u = titles.get(f, (f, None)); docs[f] = {'title': t, 'url': u}
        return f
    for m in meta:
        if m.get('form_factor') == 'vm': continue
        f = m['source']['file']; optics = per_doc.get(f, ([], []))[0]
        ifs = (m.get('hardware') or {}).get('interfaces')
        ports, groups = port_classes(ifs), port_groups(ifs)
        for k in expand_model_id(m['model_id']):
            models[k] = {'src': doc_id(f), 'o': lid(optics), 'p': ports, 'pc': groups}
    for f, (optics, hws) in per_doc.items():   # models the datasheet orders but models.json lacks
        for h in hws:
            k = norm(h)
            if k not in models: models[k] = {'src': doc_id(f), 'o': lid(optics), 'p': []}

    # FortiSwitch from the compatibility matrix
    docs['fsw-matrix'] = {'title': 'FortiSwitch-Compatible Transceivers (' + mdate[:4] + '-' + mdate[4:6] + '-' + mdate[6:] + ')', 'url': a.matrix if a.matrix.startswith('http') else None}
    for k, optics in fortiswitch_matrix(matrix).items():
        models[k] = {'src': 'fsw-matrix', 'o': lid(optics), 'p': []}
    docs['fsw-ax-matrix'] = {'title': 'FortiSwitch-AX-Compatible Transceivers (' + axdate[:4] + '-' + axdate[4:6] + '-' + axdate[6:] + ')', 'url': a.ax_matrix if a.ax_matrix.startswith('http') else None}
    for k, optics in fortiswitch_matrix(ax).items():
        models[k] = {'src': 'fsw-ax-matrix', 'o': lid(optics), 'p': []}

    data = {'generated': datetime.date.today().isoformat(), 'dsgrabber': dsg_rev, 'docs': docs, 'lists': lists,
            'models': dict(sorted(models.items()))}
    with open(a.out, 'w') as fh:
        fh.write('// Generated by tools/build_optics.py from public Fortinet datasheets and the FortiSwitch transceiver matrix. Do not edit by hand.\n')
        fh.write('window.FTNT_OPTICS = ' + json.dumps(data, separators=(',', ':')) + ';\n')
    # Point index.html at this build so browsers never pair a new page with cached old data.
    import hashlib
    idx = os.path.join(os.path.dirname(os.path.abspath(a.out)), 'index.html')
    if os.path.exists(idx):
        h = hashlib.sha256(open(a.out, 'rb').read()).hexdigest()[:10]
        html = open(idx).read(); html2 = re.sub(r'src="optics-data\.js(\?v=[0-9a-f]*)?"', f'src="optics-data.js?v={h}"', html)
        if html2 != html: open(idx, 'w').write(html2)
    print(f'{len(models)} models, {len(lists)} optic lists, {len(docs)} documents -> {os.path.normpath(a.out)}')

if __name__ == '__main__':
    main()
