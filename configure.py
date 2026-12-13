from pathlib import Path
import json
folder=Path(input('Absolute path to a private OneDrive for Business demo folder: ').strip().strip('"'))
if not folder.is_absolute() or not folder.parent.is_dir():
    raise SystemExit('Choose an absolute path under an existing OneDrive folder.')
for name in ['Incoming','Queue','Results','Decisions']:
    (folder/name).mkdir(exist_ok=True,parents=True)
Path(__file__).with_name('local.json').write_text(json.dumps({'folder':str(folder)}),encoding='utf8')
print('On the next launch, BrandGuard will use',folder)
