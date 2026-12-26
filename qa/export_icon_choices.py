"""Bundle the checked-in preview into offline HTML and a separate set of ten icon sets."""
import argparse
from base64 import b64encode
import json
from pathlib import Path
import zipfile

BASE = Path(__file__).resolve().parents[1] / 'docs' / 'icons-v0.8.1'
MIMES = {'.ico': 'image/x-icon', '.svg': 'image/svg+xml', '.png': 'image/png'}


def resource(path):
    """Encode the source bytes directly, preserving all nine Windows icon layers."""
    return 'data:' + MIMES[path.suffix] + ';base64,' + b64encode(path.read_bytes()).decode('ascii')


def preview_source(name, screens):
    """QA writes <view>-desktop.png. Keep original release images independent."""
    if screens is not None and '/' not in name and name.endswith('.png'):
        return screens / f'{Path(name).stem}-desktop.png'
    return BASE / name


def export(folder, screens=None):
    out = folder / '闪记-图标第二轮试装.html'
    archive = folder / '闪记-图标第二轮素材.zip'
    if out.exists() or archive.exists():
        raise FileExistsError('Choose a new output folder to keep existing exports intact.')
    template = (BASE / 'index.html').read_text(encoding='utf-8')
    choices = json.loads(template.split('const designs = ', 1)[1].split(';\nconst embedded', 1)[0])
    assert [d['id'] for d in choices] == [f'{n:02d}' for n in range(1, 11)]
    paths = ['filetypes.png', 'quick.png']
    for view in ('floating', 'library'):
        paths.append(f'../desktop-v0.8/{view}-desktop.png')
        paths.extend(f"{view}-{d['id']}.png" for d in choices)
    icons = {
        f"{d['id']}-{d['name']}.{ext}": f"{d['id']}.{ext}"
        for d in choices for ext in ('ico', 'svg')
    }
    for item in choices:
        icons[f"{item['id']}-{item['name']}-单色.svg"] = f"{item['id']}-mono.svg"
    payload = {path: resource(preview_source(path, screens)) for path in [*paths, *icons.values()]}
    marker = 'const embedded = {};'
    assert template.count(marker) == 1 and len(payload) == 54
    html = template.replace(marker, 'const embedded = ' + json.dumps(payload) + ';')
    folder.mkdir(exist_ok=True, parents=True)
    with out.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(html)
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as bundle:
        for name, path in icons.items():
            bundle.write(BASE / path, arcname=name)
    with zipfile.ZipFile(archive, 'r') as bundle:
        assert bundle.testzip() is None and len(bundle.infolist()) == 30
        for name, path in icons.items():
            assert bundle.read(name) == (BASE / path).read_bytes()
    print(out, out.stat().st_size)
    print(archive, archive.stat().st_size)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('--screens', type=Path, help='Fresh capture directory from qa.icon_scenes')
    args = parser.parse_args()
    export(args.folder.resolve(), args.screens)
