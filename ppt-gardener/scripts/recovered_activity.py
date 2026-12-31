"""An explicit recovery fixes source membership. Low may retain light regions in native form."""
import json,tempfile
from pathlib import Path
from package_io import require,digest
from recovery import match,store
from activation import LEVELS,crowded

def policy(mapping,regions,level):
    require(level in LEVELS,'Unknown recovery intensity')
    keys=match(mapping,regions)
    by_key={r['key']:r for r in regions}
    active=[k for k in keys if level!='low' or crowded(by_key[k])]
    return dict(level=level,html=active,native=[by_key[k]['slide'] for k in keys if k not in active])

def keep_native(args,parts,report,recovered):
    out=args.output.resolve()
    folder=out.with_suffix('.assets')
    require(out.suffix.lower()=='.pptx' and not out.exists() and not folder.exists(),'Use a fresh output')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        assets=Path(td)/'assets'
        assets.mkdir()
        info=store(assets,parts,*recovered)
        raw=(assets/'structured.pptx').read_bytes()
        report.update(regions=[],mode='structured',recovery=info,style=args.style,
                      file_sha256=digest(raw),office_runtime='not_checked')
        (assets/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        with out.open('xb') as f:f.write(raw)
        assets.rename(folder)
    return dict(file=str(out),report=str(folder/'report.json'),mode='structured',regions=[],
                recovery=info,recovery_active=report['recovery_active'])
