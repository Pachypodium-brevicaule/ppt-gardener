"""Inspect first. Render trusted templates only, on a copy of the deck."""
import argparse
from contextlib import suppress
from pathlib import Path
import sys, os, re, json, tempfile
from package_io import read, order, slide_objects, box_for, require, digest, insert, validate, save, intersect
from detect import detect, tone
from matrix import detect_matrices,render_matrix
from ranking import rankings
from survey import surveys
from columns import detect_columns
from records import detect_records,render_records
from sections import detect_sections,render_sections
from quality import VERSION,SCALES,readable,contract,check_state,measure
from render import render
from strip_photos import captioned_rows
from bygroup import bygroups,render_bygroup
from reader import detect_reader,render_reader

from focus_list import detect_focus,render_focus
from collections import Counter
from layout_views import render_periods,documents

TEMPLATES={'periods':render_periods,'bygroup':render_bygroup,'reader':render_reader,'matrix':render_matrix,'records':render_records,
           'sections':render_sections,'focus':render_focus}
from palette import PALETTES

def converter(folder):
    roots = ([Path(folder)] if folder else
             [Path(__file__).resolve().parents[2]/'vendor/office-interactive-html',
              Path(__file__).resolve().parents[1]/'vendor/office-interactive-html',
              Path(__file__).resolve().parents[2]/'office-interactive-html',
              Path(os.getenv('CODEX_HOME',str(Path.home()/'.codex')))/'skills/office-interactive-html'])
    for root in roots:
        for folder in (root/'scripts',root/'office-interactive-html/scripts',root):
            if (folder/'office_html.py').is_file():
                sys.path.insert(0,str(folder.resolve()))
                import office_html
                sys.path.pop(0)
                return office_html
    raise ValueError('Point --converter to a trusted office-interactive-html installation.')

def inspect_deck(parts,style):
    paths,size=order(parts)
    regions,skipped,recovery_candidates=[],[],[]
    for num,path in enumerate(paths,1):
        src,_,shapes=slide_objects(parts,path)
        if src.get('show') in ('0','false'):
            skipped.append(dict(slide=num,reason='hidden_slide'))
            continue
        colors=tone(parts,path,shapes)
        colors.update(PALETTES.get(style,{}),style=style)
        if not re.fullmatch(r'[\w .-]{1,80}',colors['font']): colors['font']='Malgun Gothic'
        candidates=detect(parts,path,shapes)+detect_matrices(shapes)+list(rankings(shapes))+list(surveys(shapes))+detect_records(shapes)+detect_sections(shapes)+list(detect_columns(shapes))+detect_focus(shapes)
        if not candidates:candidates.extend(captioned_rows(parts,path,shapes,size))
        if not any(r['kind']!='focus' for r in candidates):candidates.extend(bygroups(shapes))
        if num>1 and not any(r['kind']!='focus' for r in candidates):
            options=list(detect_reader(shapes,size))
            if options:candidates.append(max(options,key=lambda r:sum(len(p['text']) for item in r['items'] for p in item['parts'])))
        accepted=[]
        for idx,r in enumerate(candidates,1):
            key=f'{num}.{idx}'
            try:
                box=box_for(shapes,r['ids'],size)
                require(not any(intersect(box,t) for t in accepted),'Overlapping candidates')
                region=dict(**r,slide=num,key=key,box=box,tone=readable(colors,r),opt_in=r['kind']=='focus' or bool(r.get('paired_artwork')))
                if (r['kind']=='matrix' and len(r['items'])>=4
                        and all(re.fullmatch(r'(?:19|20)\d\d년?',i['label']) for i in r['items'])
                        and box[2]>box[3]*4.5):
                    region.update(opt_in=True,reason='여러 연도의 실적을 가로로 비교하는 표입니다. 연도별 전환을 요청한 경우에만 적용합니다.')
                contract(region,parts)
                accepted.append(box)
                regions.append(region)
            except ValueError as e: skipped.append(dict(slide=num,key=key,reason=str(e)))
        if not accepted:
            from source_plan import hints, _rels
            recovery_candidates.extend(dict(slide=num,**h) for h in hints(shapes,_rels(parts,path)))
        if not candidates:
            if any(t['kind']=='pic' and t['box'] and t['box'][2]*t['box'][3]>=.88*size[0]*size[1] for t in shapes):
                code='large_picture'
            elif any(t['node'].find('.//{*}tbl') is not None for t in shapes):
                code='no_supported_table'
            elif any(t['node'].find('.//{*}chart') is not None for t in shapes):
                code='no_matched_chart'
            else:code='no_supported_structure'
            skipped.append(dict(slide=num,reason=code))
    # Limit automatic pagination to the densest bodies in a long report.
    bodies=[r for r in regions if r['kind']=='reader']
    for b in sorted(bodies,key=lambda r:-sum(len(p['text']) for i in r['items'] for p in i['parts'])/(r['box'][2]*r['box'][3]))[3:]:
        b['opt_in']=True
    return dict(size=size,slides=len(paths),regions=regions,skipped=skipped,recovery_candidates=recovery_candidates)

def brief(report):
    """Compact plan that does not print cell contents or paragraph text."""
    rows=[]
    for r in report['regions']:
        fields={k:r[k] for k in ('key','template','ids','opt_in','reason')}
        fields.update(states=len(r['items']),box=[round(x,2) for x in r['box']])
        rows.append(fields)
    return dict(source_sha256=report['source_sha256'],slides=report['slides'],regions=rows,
                recovery_candidates=report.get('recovery_candidates',[]),
                skipped=dict(Counter(s['reason'] for s in report['skipped'])))

def browser(pw):
    for channel in (None,'chrome','msedge'):
        try: return pw.chromium.launch(channel=channel,headless=True)
        except Exception as exc: last=exc
    raise last

def capture(app,html,r,static=False,parts=None):
    """Exercise the full state space before packaging. Never execute sources from the PPTX."""
    w,h=[round(x) for x in r['box'][2:]]
    ctx=app.new_context(offline=True,viewport=dict(width=w,height=h),device_scale_factor=1.5,
                        service_workers='block')
    page=ctx.new_page()
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    def block(route):
        errors.append('External request in renderer')
        route.abort()
    page.route('**/*',block)
    try:
        page.set_default_timeout(4000)
        page.set_content(html,wait_until='load')
        page.evaluate('document.fonts.ready')
        page.evaluate('Promise.all([...document.images].map(i => i.decode()))')
        if r['kind']=='prompt':
            from prompt_boxes import exercise
            verified=exercise(page,r,html)
            require(not errors,'Runtime error '+str(errors))
            return verified
        if 'compare_column' in r:
            from compare import exercise
            require(not static,'Comparison requires interactive output')
            verified=exercise(page,r)
            require(not errors,'Runtime error '+str(errors))
            return verified
        n=len(r['items'])
        start=int(page.locator('body').get_attribute('data-active'))
        require(0<=start<n and page.locator('button[data-index]').count()==n,'Invalid initial selection')
        check_state(page,r,start,parts)
        measure(page,r,1,start)
        if static:
            style=page.add_style_tag(content='#prev,#next,header span,.live-only {display:none!important}')
            measure(page,r,1,start)
        page.mouse.move(0,0)
        preview=page.screenshot(animations='disabled')
        if static:style.evaluate('s=>s.remove()')
        for scale in SCALES:
            page.set_viewport_size(dict(width=round(w*scale),height=round(h*scale)))
            page.evaluate('new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))')
            for i in range(n):
                btn=page.locator(f'button[data-index="{i}"]')
                btn.click()
                page.wait_for_function('i=>document.body.dataset.active===i',arg=str(i))
                check_state(page,r,i,parts)
                measure(page,r,scale,i)
        require(not errors,'Runtime error '+str(errors))
        return preview,dict(initial_index=start,clicked=n,viewport=[w,h],scales=list(SCALES),
                            states_tested=n*len(SCALES),quality='pass')
    finally: ctx.close()

def build_html(r,parts):
    if r['kind']=='prompt':
        from prompt_boxes import render as render_prompt
        return render_prompt(r)
    if 'compare_column' in r:
        from compare import render_compare
        return render_compare(r)
    if r.get('variant')=='documents':return documents(r,parts)
    if r['kind'] in ('years','gallery'):
        return render(r,parts,r['tone'])
    return TEMPLATES[r['kind']](r,r['tone'])

def convert(args,parts,report,recovered=None):
    from playwright.sync_api import sync_playwright,Error as PlaywrightError
    office=converter(args.converter)
    out=args.output.resolve()
    folder=out.with_suffix('.assets')
    require(out.suffix.lower()=='.pptx' and not out.exists() and not folder.exists(),'Choose a fresh .pptx and assets path')
    wanted=set(args.only.split(',')) if args.only else None
    if wanted:
        require(wanted<={r['key'] for r in report['regions']},'Unknown --only region')
        report['regions']=[r for r in report['regions'] if r['key'] in wanted]
    else:
        def selected(r):return not r['opt_in'] or (args.include_focus and r['kind']=='focus')
        for r in report['regions']:
            if not selected(r): report['skipped'].append(dict(slide=r['slide'],key=r['key'],reason='Additional selectable region'))
        report['regions']=[r for r in report['regions'] if selected(r)]
    require(report['regions'],'No eligible regions. Inspect candidates first and keep the original.')
    out.parent.mkdir(parents=True,exist_ok=True)
    result=parts.copy()
    paths,_=order(parts)
    report.update(mode=args.mode,converter=Path(office.__file__).name,style=args.style)
    with tempfile.TemporaryDirectory(dir=out.parent) as td, sync_playwright() as pw:
        tmp=Path(td)
        assets=tmp/'assets'
        assets.mkdir()
        if recovered:
            from recovery import store
            report['recovery']=store(assets,parts,*recovered)
        app=browser(pw)
        for r in report['regions']:
            base=r['key']+'-'+r['kind']
            if r['kind']=='years' and args.focus_year:
                years=[i['year'] for i in r['items']]
                require(args.focus_year in years,'Opening year not present on slide '+str(r['slide']))
                r['initial']=years.index(args.focus_year)
            try:
                html=build_html(r,parts)
                require(len(html.encode('utf-16-le'))//2<=5_000_000,'Over local size budget. Check media and reduce selection.')
                png,r['browser_test']=capture(app,html,r,args.mode=='static',parts)
            except (ValueError,PlaywrightError) as e:
                if wanted:raise ValueError(f"{r['key']} rejected: {e}") from e
                report['skipped'].append(dict(slide=r['slide'],key=r['key'],reason=str(e)[:450]))
                continue
            page=assets/(base+'.html')
            page.write_bytes(html.encode())
            poster=assets/(base+'.png')
            poster.write_bytes(png)
            donor=tmp/(base+'.pptx')
            built=office.build([page],donor,poster=poster,box=(0,0,640,360))
            require(built.get('source_match') and built.get('package')=='ok','Converter verification failed')
            r.update(html_sha256=digest(html.encode()),png_sha256=digest(png),
                     audit=built['sources'][0]['findings'],utf16=len(html.encode('utf-16-le'))//2)
            r.update(insert(result,paths[r['slide']-1],r,read(donor),args.mode=='static'))
        app.close()
        report['regions']=[r for r in report['regions'] if 'shape' in r]
        require(report['regions'],'No region passed the quality checks. '+str(report['skipped'][-3:]))
        report.update(template_version=VERSION,checks=['source values','geometry','control size','contrast on solid backgrounds','other slide content','package links'])
        if report.get('prompt_boxes'):
            report['checks']=['request shape','exact bounds','click and visible change at two sizes',
                              'other slide content','package links']
        candidate=tmp/'converted.pptx'
        save(result,candidate)
        report['package']=validate(parts,read(candidate),report['regions'])
        report['file_sha256']=digest(candidate.read_bytes())
        report['office_runtime']='not_checked'
        (assets/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        # Exclusive creation guards the original even if the requested path changed during rendering.
        with out.open('xb') as f: f.write(candidate.read_bytes())
        assets.rename(folder)
    return {**({'recovery':report['recovery'],'recovery_active':report.get('recovery_active'),'structured':str(folder/'structured.pptx')} if recovered else {}),
            'file':str(out),'report':str(folder/'report.json'),
            'regions':[dict(key=r['key'],kind=r['kind'],**r['browser_test']) for r in report['regions']],
            'package':report['package'],'withheld':[s for s in report['skipped'] if 'key' in s]}

def main():
    with suppress(AttributeError): sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    fill=sub.add_parser('fill',help='Replace [description] boxes with local interactive HTML')
    fill.add_argument('input',type=Path)
    fill.add_argument('-o','--output',required=True,type=Path)
    fill.add_argument('--expect',help='Only transform the inspected version')
    fill.add_argument('--only',help='Comma-separated request keys from inspect')
    fill.add_argument('--spec',type=Path,help='Source-bound agent widget specification')
    fill.add_argument('--reviewed-html',action='store_true',help='Execute only personally reviewed local HTML')
    fill.add_argument('--converter')
    fill.set_defaults(mode='interactive',style='auto',include_focus=False,focus_year=None)
    scan_cmd=sub.add_parser('scan',help='Export local text, photo IDs and numbered source tokens')
    scan_cmd.add_argument('input',type=Path)
    scan_cmd.add_argument('-o','--output',required=True,type=Path)
    import activation
    for name in ['inspect','apply','clean']:
        p=sub.add_parser(name)
        p.add_argument('input',type=Path)
        p.add_argument('--active','--active-level',choices=activation.LEVELS,type=str.lower,default='medium',
                       help='Automatic conversion intensity (default medium)')
        p.add_argument('--style',choices=['auto','paper','ink'],default='auto')
        if name=='inspect':
            p.add_argument('--summary',action='store_true',help='Show candidates without raw data')
        if name in ('apply','clean'):
            p.add_argument('--plan',type=Path,help='Rebuild regions identified by an agent using scan')
            p.add_argument('--expect',help='Only transform the inspected version of the input (SHA-256)')
            p.add_argument('-o','--output',required=True,type=Path)
            p.add_argument('--converter',help='Trusted office-interactive-html folder')
            if name=='clean':
                p.add_argument('--compare-column', type=int,
                               help='Keep a recovered table visible and compare one metric (1-based, requires --plan --active high)')
                p.add_argument('--layout',help='Restrict structural cleanup to listed slide numbers (comma separated)')
                p.add_argument('--no-layout',action='store_true',help='Use existing regions without moving neighbors')
            p.add_argument('--only',help='Comma-separated keys from inspect, e.g. 1.1,3.1')
            p.add_argument('--include-focus',action='store_true',help='Also emphasize individual bullet points for presenting')
            p.add_argument('--focus-year',help='Open this year if it occurs in every selected time series')
            p.add_argument('--mode',choices=['interactive','static'],default='interactive')
    args=parser.parse_args()
    require(args.input.suffix.lower()=='.pptx','Only .pptx is supported')
    from io import BytesIO
    raw=args.input.read_bytes()
    sha=digest(raw)
    if getattr(args,'expect',None):
        require(sha==args.expect.lower(),'Source changed. Inspect again before selecting regions.')
    parts=read(BytesIO(raw))
    if args.action=='fill':
        from prompt_boxes import prepare
        result=convert(args,parts,prepare(args,parts,sha))
        print(json.dumps(result,indent=2,ensure_ascii=False))
        return
    if args.action=='scan':
        from source_plan import scan
        info=scan(parts,sha)
        with args.output.open('x',encoding='utf8') as f:json.dump(info,f,ensure_ascii=False,indent=2)
        print(json.dumps(dict(manifest=str(args.output),source_sha256=sha,slides=len(info['slides'])),ensure_ascii=False))
        return
    import layout
    if args.action=='clean':
        if args.compare_column is not None:
            require(args.plan and args.active=='high' and args.mode=='interactive',
                    'Use --compare-column with --plan --active high and interactive output')
        require(not (args.layout and (args.only or args.include_focus or args.focus_year or args.plan or args.no_layout)),
                'Choose one selection method')
    if args.action!='inspect' and (args.only or args.include_focus or args.focus_year):
        require(args.active=='medium','Explicit targets override automatic scope. Use --active with automatic selection only.')
    recovered=None
    if getattr(args,'plan',None):
        from recovery import restore,match,explicit_units
        require(not (args.only or args.include_focus or args.focus_year),'Use only the regions in the plan')
        plan=json.loads(args.plan.read_text(encoding='utf-8-sig'))
        original=parts
        parts,mapping=restore(original,sha,plan)
        preferred=explicit_units(plan,mapping)
        if preferred!=plan:
            plan=preferred
            parts,mapping=restore(original,sha,plan)
        recovered=(plan,mapping)
    report=inspect_deck(parts,args.style)
    report['source_sha256']=sha
    if args.action=='inspect':
        proposals=layout.catalog(parts)
        selected,policy,counts=activation.preview(parts,report,proposals,args.active)
        if args.summary:report=brief(report)
        else:activation.recolor(parts,report['regions'],args.style)
        from prompt_boxes import scan as requests
        boxes=requests(parts)
        if boxes:
            report['prompt_boxes']=[{k:v for k,v in b.items() if k!='prompt'} for b in boxes] if args.summary else boxes
        report.update(activation=policy,levels=counts,
                      layouts=[layout.summary(q) if args.summary else q for q in selected])
    elif recovered or args.only or args.include_focus or args.focus_year:
        if recovered:
            from recovered_activity import policy,keep_native
            report['recovery_active']=policy(mapping,report['regions'],args.active)
            args.only=','.join(report['recovery_active']['html'])
            if getattr(args,'compare_column',None) is not None:
                from compare import configure
                configure(report['regions'],report['recovery_active']['html'],args.compare_column)
                report['compare_column']=args.compare_column
            if not args.only:
                result=keep_native(args,parts,report,recovered)
                print(json.dumps(result,indent=2,ensure_ascii=False))
                return
        activation.recolor(parts,report['regions'],args.style)
        report['source_palette']=True
        report=convert(args,parts,report,recovered)
    else:
        proposals=layout.catalog(parts) if args.action=='clean' and not args.no_layout else []
        report=activation.execute(args,parts,report,proposals,sha,convert)
    print(json.dumps(report,indent=2,ensure_ascii=False))

if __name__=='__main__':
    try: main()
    except (ValueError,OSError) as err: raise SystemExit(str(err))
