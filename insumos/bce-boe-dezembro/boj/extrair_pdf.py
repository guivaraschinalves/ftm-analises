import pypdf, re, glob, os
def pars(f):
    r = pypdf.PdfReader(f)
    linhas = []
    for p in r.pages:
        ls = [l.rstrip() for l in p.extract_text().split('\n')]
        ls = [l for l in ls if not re.fullmatch(r'\s*\d*\s*', l)]
        # notas de rodapé: do 1º "N Texto" até o fim da página
        for i, l in enumerate(ls):
            if re.match(r'^\d{1,2} [A-Z]', l) and i > 0:
                ls = ls[:i]; break
        linhas += ls
    fim = next(i for i, l in enumerate(linhas) if l.strip() == 'Reference')
    linhas = linhas[:fim]
    ini = next(i for i, l in enumerate(linhas) if l.strip() in ('Statement on Monetary Policy', 'Change in the Guideline for Money Market Operations')) + 1
    cab = linhas[:ini]
    linhas = linhas[ini:]
    larg = max(len(l) for l in linhas)
    linhas = [l for l in linhas if l.strip()]
    out, cur = [], ''
    for i, l in enumerate(linhas):
        l = l.strip()
        l = re.sub(r'(?<=[a-z\)])\d(,\d)*$', '', l)
        l = re.sub(r'(?<=[a-z\)]\.)\d(,\d)*(?=$| \[)', '', l)
        novo = re.match(r'^(\d\. |\(\d\) |\[Note|Attachment$|Economic Activity and Prices in Japan)', l)
        if novo and cur:
            out.append(cur); cur = ''
        cur = (cur + ' ' + l).strip() if not cur.endswith('-') or cur.endswith(' -') else cur + l
        if l.endswith(('.', ':')) and len(l) < 0.8 * larg or l in ('Attachment',) or l.startswith('Economic Activity and Prices in Japan') or (re.match(r'^(\d\. |\(\d\) )', l) and not l.endswith(('.', ':')) and len(l) < 0.8*larg):
            out.append(cur); cur = ''
    if cur: out.append(cur)
    m = []
    for p in out:
        if m and p.startswith('Responses, '):
            m[-1] += ' ' + p
        else:
            m.append(p)
    return cab, m
for f in sorted(glob.glob('/tmp/boj/pdf/*.pdf')):
    cab, ps = pars(f)
    nome = os.path.basename(f)[:-4]
    with open('/tmp/boj/txt/%s.txt' % nome, 'w') as g:
        g.write('\n'.join(ps) + '\n')
    print('=====', nome, [c for c in cab if c.strip()][:4], len(ps))
    for p in ps: print('  >', p[:110], '...', p[-50:])
