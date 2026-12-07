# usage: python3 -I parse_menu.py bbox.html  -> JSON week on stdout
import re,sys,json,html
src=open(sys.argv[1],encoding='utf-8').read()
W=[(float(a),float(b),float(c),float(d),html.unescape(t)) for a,b,c,d,t in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>',src)]
# header: categories by y ~ 50-62
hdr=[w for w in W if 45<w[1]<65]
CATS=[("suppe","Tagessuppe"),("klassiker","Klassiker"),("chef","Chef's Spezial"),("fleischlos","Bewusst Fleischlos"),("topf","Suppentopf")]
keys=["Tagessuppe","Klassiker","Chef","Bewusst","Suppentopf"]
cx=[]
for k in keys:
    ws=[w for w in hdr if w[4].startswith(k)]
    first=ws[0]
    # extend over the header phrase on same line
    line=sorted([w for w in hdr if abs(w[1]-first[1])<1],key=lambda w:w[0])
    # phrase = contiguous words starting from first with gap<10
    i=line.index(first);x0=first[0];x1=first[2]
    for w in line[i+1:]:
        if w[0]-x1<8: x1=w[2]
        else: break
    cx.append((x0+x1)/2)
bounds=[cx[0]-(cx[1]-cx[0])/2]+[(cx[i]+cx[i+1])/2 for i in range(4)]+[cx[4]+(cx[4]-cx[3])/2]
# days: rotated labels at x<60 with date dd.mm.
days=sorted([w for w in W if w[0]<60 and re.fullmatch(r'\d\d\.\d\d\.',w[4])],key=lambda w:w[1])
rng=re.search(r'(\d\d)\.(\d\d)\.(\d{4})\s*-\s*(\d\d)\.(\d\d)\.(\d{4})',' '.join(w[4] for w in W if w[1]<40))
year=int(rng.group(3)); kw=re.search(r'KW\s+(\d+)',' '.join(w[4] for w in W if w[1]<40)).group(1)
lki=sorted(set(round(w[1]) for w in W if w[4]=='LKI:'))
# row band: day i spans from previous LKI line to its LKI line
def band(i):
    lo=lki[i-1]+6 if i>0 else 66
    hi=lki[i]+6 if i<len(lki) else 999
    return lo,hi
assert len(lki)==len(days),(len(lki),len(days))
out={"kw":int(kw),"von":"%s-%s-%s"%(rng.group(3),rng.group(2),rng.group(1)),"bis":"%s-%s-%s"%(rng.group(6),rng.group(5),rng.group(4)),"tage":{}}
for i,dw in enumerate(days):
    d,m=dw[4][:2],dw[4][3:5]
    y=year if not(m=='01' and rng.group(2)=='12') else year+1
    lo,hi=band(i); row={}
    for ci,(key,_) in enumerate(CATS):
        cell=[w for w in W if w[0]>=62 and lo<=w[1]<hi and bounds[ci]<=(w[0]+w[2])/2<bounds[ci+1] and not w[4].startswith(('LKI','ST:')) and not re.fullmatch(r'\d+;',w[4])]
        norm=[w for w in cell if w[3]-w[1]>9]; sup=[w for w in cell if w[3]-w[1]<=9]
        lines=[]
        for w in sorted(norm,key=lambda w:w[1]):
            for L in lines:
                if abs(L[0]-w[1])<2: L[1].append(w);break
            else: lines.append([w[1],[w]])
        for s in sup:  # attach to line whose top is 1..4 below the superscript top
            best=min(lines,key=lambda L:abs(L[0]-2.5-s[1])) if lines else None
            if best and abs(best[0]-2.5-s[1])<4: best[1].append(s)
            else: lines.append([s[1]+2.5,[s]])  # orphan superscript line
        lines.sort(key=lambda L:L[0])
        toks=[]
        for L in lines:
            for w in sorted(L[1],key=lambda w:w[0]):
                toks.append(('S' if w[3]-w[1]<=9 else 'N',w[4]))
        # orphan superscript lines that sit between text lines: attach to preceding token stream as allergens (they are)
        txt='';insup=False
        for k,t in toks:
            if k=='S':
                t=t.rstrip(',')
                txt+=('{'+t if not insup else ','+t);insup=True
            else:
                if insup: txt+='}';insup=False
                txt+=' '+t
        if insup: txt+='}'
        txt=re.sub(r'\s+',' ',txt).strip()
        txt=re.sub(r'\s+,',',',txt).replace(' }','}')
        txt=re.sub(r'(\S)\{',r'\1 {',txt)
        txt=re.sub(r',\s*,',',',txt).strip(' ,')
        txt=re.sub(r'(\w)- (\w)',r'\1-\2',txt)
        if txt: row[key]=txt
    out["tage"]["%d-%s-%s"%(y,m,d)]=row
print(json.dumps(out,ensure_ascii=False,indent=1))
