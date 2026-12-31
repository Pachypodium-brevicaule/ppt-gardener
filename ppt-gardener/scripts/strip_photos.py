"""Require a one-to-one match between each photo and an adjacent caption."""
from detect import _picture,_rels
from package_io import ns,box_for

def captioned_rows(parts,path,shapes,size):
    links=_rels(parts,path)
    photos=[s for s in shapes if s['kind']=='pic' and not s['unsafe'] and min(s['box'][2:])>=108 and _picture(s,links)]
    if not 3<=len(photos)<=5:return
    photos.sort(key=lambda p:p['box'][0])
    left,top,w,h=photos[0]['box']
    items=[];ids=[];right=left
    for pic in photos:
        x,y,width,height=pic['box']
        if x<right or max(abs(y-top),abs(height-h))>12 or abs(width/w-1)>.17:return
        right=x+width
        labels=[]
        for s in shapes:
            if (s['unsafe'] or s['kind']!='sp' or not 2<=len(s['text'])<=48 or
                s['node'].xpath('.//a:fld|.//a:blip|.//a:buChar|.//a:buAutoNum|.//a:highlight',namespaces=ns)):continue
            a,b,c,d=s['box']
            if c<=width*1.16 and abs(a+c/2-x-width/2)<=width*.13 and -2<=b-y-height<=18:
                labels.append(s)
        if len(labels)!=1:return
        label=labels[0]
        item=_picture(pic,links)
        ids.extend([pic['id'],label['id']])
        item['label']=label['text'];items.append(item)
    if len(set(i['label'] for i in items))!=len(items) or len(set(i['part'] for i in items))!=len(items):return
    try:box=box_for(shapes,ids,size)
    except ValueError:return
    if box[2]<650 or box[3]<len(photos)*51:return
    yield dict(kind='gallery',variant='captioned',ids=ids,items=items,
               reason='각 사진 바로 아래의 원문 설명과 사진이 일대일로 연결됩니다.')

STYLE="""
main{grid-template-columns:49% 51%;align-items:stretch}
#photo{object-fit:contain;cursor:pointer}
nav{display:grid;grid-auto-rows:1fr}
nav button{display:grid;grid-template-columns:23% 1fr;align-items:center;padding:1vh 1.4vw;gap:1.65vw;
 border-bottom:1px solid color-mix(in srgb,var(--ink) 20%,transparent);
 text-align:left;font-size:clamp(12px,2.1vw,24px);line-height:1.22}
nav img{object-fit:contain}
nav button[aria-pressed=true]{background:var(--ink);color:var(--paper)}
"""
BODY='<main><img id="photo" alt=""><nav></nav></main>'
JS="""
const photo = get('photo'), nav = document.querySelector('nav');
buttons.forEach((b,j)=>{
 const image=document.createElement('img'), text=document.createElement('span');
 image.src=items[j].src;image.alt='';text.textContent=items[j].label;
 b.append(image,text);nav.append(b)
});
photo.onclick=()=>select(active+1);
function update(item,i){
 photo.src=item.src;photo.alt=item.label;
 buttons.forEach((b,j)=>b.lastElementChild.id=j===i?'caption':'label'+j)
}
"""
