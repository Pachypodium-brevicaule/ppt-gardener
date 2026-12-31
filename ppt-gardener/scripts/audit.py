"""Check a returned deck against the inspected original and local renderers."""
import argparse,json
from pathlib import Path
from package_io import digest,read,validate,require
from upgrade import VERSION,inspect_deck,build_html,SCALES
from native import verify,normalize

def audit(source,output):
    assets=output.with_suffix('.assets')
    require(source.resolve()!=output.resolve(),'Need a separate copy')
    before,after=read(source),read(output)
    record=assets/'report.json'
    require(record.is_file(),'No transformation record. This deck cannot be certified.')
    report=json.loads(record.read_text(encoding='utf8'))
    require(report['source_sha256']==digest(source.read_bytes()),'Different source')
    require(report['file_sha256']==digest(output.read_bytes()),'Deck changed after build')
    if 'prompt_boxes' in report:
        from prompt_boxes import audit as check_boxes
        return check_boxes(before,after,report,assets)
    if 'recovery' in report:
        from recovery import restore,match
        info=report['recovery']
        plan=assets/'plan.json'
        native=assets/'structured.pptx'
        require(digest(plan.read_bytes())==info['plan_sha256'] and digest(native.read_bytes())==info['structured_sha256'],
                'Changed plan or intermediate deck')
        before,mapping=restore(before,report['source_sha256'],json.loads(plan.read_text(encoding='utf8')))
        require(mapping==json.loads((assets/'source-map.json').read_text(encoding='utf8')) and before==read(native),
                'Source map or recovered package mismatch')
        for key,field in [('cells','cells'),('photos','photos')]:
            require(info[key]==sum(len(r.get(field,[])) for r in mapping['regions']),'Wrong recovery counts')
    mode=report['mode']
    if 'compare_column' in report:
        require('recovery' in report and report.get('recovery_active',{}).get('level')=='high'
                and mode=='interactive','Unexpected comparison mode')
    if 'recovery_active' in report:
        from recovered_activity import policy
        require('recovery' in report and 'layout' not in report and report['style'] in ('auto','paper','ink'),'Bad recovery profile')
        expected_policy=policy(mapping,inspect_deck(before,report['style'])['regions'],report['recovery_active']['level'])
        require(expected_policy==report['recovery_active'],'Changed recovery selection')
        if not expected_policy['html']:
            require(mode=='structured' and not report['regions'] and before==after,'Unexpected edits to structured content')
            return dict(mode=mode,slides=expected_policy['native'],objects=0,result='pass')
    if 'layout' in report:
        if 'activation' in report:
            from activation import replay
            before,expected_regions=replay(before,report,inspect_deck)
        else:
            from layout import replay
            before,expected_regions=replay(before,report)
        pages=sorted({q['slide'] for q in report['layout']}|{r['slide'] for r in expected_regions})
        if not expected_regions:
            require(mode=='reflow' and before==after,'Unexpected native layout edits')
            return dict(mode=mode,slides=pages,result='pass',objects=0)
    if mode=='native':
        verify(before,after)
        expected,changes=normalize(before)
        require(changes and changes==report['changes'] and after==expected,'Different native edits')
        return dict(mode=mode,slides=[c['slide'] for c in changes],result='pass')
    require(mode in ('interactive','static') and report['template_version']==VERSION,'Unexpected mode or version')
    require(report['style'] in ('auto','paper','ink'),'Unknown colour mode')
    detected=dict(regions=expected_regions) if 'layout' in report else inspect_deck(before,report['style'])
    if report.get('source_palette') and 'layout' not in report:
        from activation import recolor
        recolor(before,detected['regions'],report['style'])
    if 'recovery' in report:
        keys=match(mapping,detected['regions'])
        if 'compare_column' in report:
            from compare import configure
            configure(detected['regions'],keys,report['compare_column'])
        require(sorted(report.get('recovery_active',{}).get('html',keys))==sorted(r['key'] for r in report['regions']),'Unexpected recovery target')
    reference={r['key']:r for r in detected['regions']}
    cases=report['regions']
    require(cases and len(set(c['key'] for c in cases))==len(cases),'Missing or repeated objects')
    for c in cases:
        r=reference[c['key']]
        if 'initial' in c and c['kind']=='years':r['initial']=c['initial']
        require(all(r[key]==c.get(key) for key in ('kind','ids','box','slide','template','tone')),'Region changed')
        name=c['key']+'-'+c['kind']
        check=c['browser_test']
        expected_checks=len(SCALES)*len(r['items'])
        require(c.get('compare_column')==r.get('compare_column'),'Comparison column changed')
        if 'compare_column' in r:
            from compare import tested_states
            expected_checks=tested_states(len(r['items']))
            require(c['headers']==r['headers'] and c['items']==r['items'],'Comparison data changed')
        if 'recovery' in report:
            require(r.get('initial',0)==c.get('initial',0)==check['initial_index'],'Opening selection changed')
        require(check['quality']=='pass' and check['clicked']==len(r['items']) and
                check['scales']==list(SCALES) and check['states_tested']==expected_checks,'Incomplete browser record')
        require(digest(build_html(r,before).encode('utf8'))==c['html_sha256']==digest((assets/(name+'.html')).read_bytes()),'Rendered output no longer matches source')
        require(bool(c['web'])==(mode=='interactive'),'Web object mode mismatch')
        require(digest((assets/(name+'.png')).read_bytes())==c['png_sha256'],'Poster changed')
    require(validate(before,after,cases)==report['package'],'Package mismatch')
    if 'recovery_active' in report:
        pages=sorted(r['slide'] for r in mapping['regions'])
    return dict(**({'recovery':{k:info[k] for k in ('photos','cells')}} if 'recovery' in report else {}),
                result='pass',mode=mode,slides=pages if 'layout' in report or 'recovery_active' in report else sorted(set(c['slide'] for c in cases)),
                objects=len(cases),recorded_browser_checks=sum(c['browser_test']['states_tested'] for c in cases))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('original',type=Path);p.add_argument('copy',type=Path)
    a=p.parse_args()
    try:print(json.dumps(audit(a.original,a.copy),ensure_ascii=False,indent=2))
    except (ValueError,OSError,KeyError,TypeError,IndexError) as e:raise SystemExit('Audit failed: '+str(e))
