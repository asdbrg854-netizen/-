#!/usr/bin/env python3
"""Fill empty msgstr entries in a .po file in place (no re-wrapping, minimal diff).
usage: po_apply.py <file.po> <translations.json>   # json: {msgid: msgstr}
Validates printf placeholders, leading/trailing whitespace and newline count; rejects bad ones."""
import sys, json, re, ast, collections

PH = re.compile(r'%(?:\d+\$)?[-+ #0]*\d*(?:\.\d+)?(?:ll|l|z|h)?[sdiuxXcfp%]|\{[A-Za-z0-9_]*\}|<[^>]+>')

def unq(lines):
    return ''.join(ast.literal_eval(l.strip()) for l in lines)

def esc(s):
    return '"' + s.replace('\\','\\\\').replace('"','\\"').replace('\n','\\n').replace('\t','\\t') + '"'

def check(src, dst):
    errs=[]
    if collections.Counter(PH.findall(src)) != collections.Counter(PH.findall(dst)):
        errs.append('placeholders differ: %r vs %r' % (PH.findall(src), PH.findall(dst)))
    if src.count('\n') != dst.count('\n'): errs.append('newline count differs')
    if src[:1].isspace() != dst[:1].isspace() or src[-1:].isspace() != dst[-1:].isspace():
        errs.append('leading/trailing whitespace differs')
    if not dst.strip(): errs.append('empty')
    return errs

def main(po_path, js_path):
    tr = json.load(open(js_path, encoding='utf-8'))
    text = open(po_path, encoding='utf-8').read()
    blocks = text.split('\n\n')
    applied = 0; rejected = []; seen=set()
    for bi, blk in enumerate(blocks):
        lines = blk.split('\n')
        if any(l.startswith('#~') for l in lines): continue
        # locate msgid and msgstr
        mi = next((i for i,l in enumerate(lines) if l.startswith('msgid ')), None)
        if mi is None or any(l.startswith('msgid_plural') for l in lines): continue
        si = next((i for i,l in enumerate(lines) if l.startswith('msgstr ')), None)
        if si is None: continue
        j = mi+1
        idl=[lines[mi][6:]]
        while j < len(lines) and lines[j].startswith('"'): idl.append(lines[j]); j+=1
        msgid = unq(idl)
        if msgid == '' or msgid not in tr: continue
        # current msgstr must be empty
        k = si+1; cont=[lines[si][7:]]
        while k < len(lines) and lines[k].startswith('"'): cont.append(lines[k]); k+=1
        if unq(cont) != '' and not __import__('os').environ.get('FORCE'): continue
        new = tr[msgid]; seen.add(msgid)
        errs = check(msgid, new)
        if errs: rejected.append((msgid, errs)); continue
        lines[si:k] = ['msgstr ' + esc(new)]
        blocks[bi] = '\n'.join(lines); applied += 1
    open(po_path,'w',encoding='utf-8').write('\n\n'.join(blocks))
    missing = [m for m in tr if m not in seen and not any(m==r[0] for r in rejected)]
    print(f'{po_path}: applied={applied} rejected={len(rejected)} not_found_or_already_translated={len(missing)}')
    for m,e in rejected: print('  REJECT', repr(m[:60]), e)

if __name__=='__main__': main(sys.argv[1], sys.argv[2])
