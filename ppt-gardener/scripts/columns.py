"""Several aligned columns with their own headings, body paragraphs and optional quotations."""
from sections import _paragraphs,_NOTES
from package_io import ns

def _flat(s):
    if s['kind']!='sp' or s['unsafe'] or not s['text'] or not s['box']:return []
    n=s['node']
    if n.xpath('.//a:highlight|.//a:blip|.//a:gradFill|.//a:fld|.//a:rPr[@strike and @strike!="noStrike"]|.//a:rPr[@baseline and @baseline!="0"]',namespaces=ns):return []
    rows=_paragraphs(n)
    if not rows or any(r.level or _NOTES.match(r.text) for r in rows):return []
    return rows

def _header(s):
    rows=_flat(s)
    return (len(rows)==1 and rows[0].bold and not rows[0].bullet and 3<=len(rows[0].text)<=55 and
            '\n' not in rows[0].text and s['box'][2]>=170 and 24<=s['box'][3]<=100)

def detect_columns(shapes):
    heads=sorted((s for s in shapes if _header(s)),key=lambda s:s['box'][0])
    used=set()
    for anchor in heads:
        y=anchor['box'][1]
        headers=[s for s in heads if abs(s['box'][1]-y)<=4]
        if not 2<=len(headers)<=4 or any(s['id'] in used for s in headers):continue
        if len({s['text'] for s in headers})!=len(headers):continue
        if any(not 0<=r['box'][0]-l['box'][0]-l['box'][2]<=105 for l,r in zip(headers,headers[1:])):continue
        items=[];ids=[];ends=[];starts=[]
        for h in headers:
            left,top,w,height=h['box']
            body=sorted([s for s in shapes if s['box'] and s['box'][1]>top and
                        abs(s['box'][0]-left)<=3 and abs(s['box'][2]-w)<=4],key=lambda s:s['box'][1])
            if not 1<=len(body)<=4:break
            last=top+height
            paragraphs=[]
            for j,s in enumerate(body):
                rows=_flat(s)
                if not rows or not -1<=s['box'][1]-last<=50:break
                if j==0 and not all(r.bullet in ('•','▪','●','–') and not r.bold for r in rows):break
                if j>0 and rows[0].text[0] not in ('"','“','‘','「','«','『'):break
                paragraphs.extend((r.bullet+' ' if r.bullet else '')+r.text for r in rows)
                last=s['box'][1]+s['box'][3]
            else:
                detail='\n'.join(paragraphs)
                if not 65<=len(detail)<=1700:break
                items.append(dict(heading=h['text'],detail=detail))
                ids.extend([h['id']]+[s['id'] for s in body])
                ends.append(last);starts.append(body[0]['box'][1])
                continue
            break
        if (len(items)!=len(headers) or max(starts)-min(starts)>6 or max(ends)-min(ends)>125 or
            min(ends)-y<260 or sum(len(it['detail']) for it in items)<700):continue
        used.update(ids)
        yield dict(kind='sections',variant='columns',items=items,ids=ids,
                   reason=f'같은 높이에서 시작하는 {len(items)}개 열을 원래 제목으로 전환하고 각 열의 인용문과 본문을 함께 유지합니다.')
