import build, tempfile, shutil, hashlib, zipfile, json
from pathlib import Path
def fixture(name,tmp):
    archive=tmp/(name+'.zip')
    with zipfile.ZipFile(archive,'w') as z:
        prefix=name+'-web-1.0/'
        z.writestr(prefix+'index.html','<p>Testpaket</p>')
        z.writestr(prefix+'snippets/eframe/inline0.js','export default 1')
        z.writestr(prefix+'app.wasm',b'wasm')
    return archive,'sha256:'+hashlib.sha256(archive.read_bytes()).hexdigest(),'v1.0'
with tempfile.TemporaryDirectory() as work:
    src=build.ROOT
    build.ROOT=Path(work)
    for folder in ['site','apps']: shutil.copytree(src/folder,build.ROOT/folder)
    build.build(fixture)
    out=build.ROOT/'dist'
    html=(out/'index.html').read_text()
    assert html.count('<article ')==6
    for name in build.APPS:
        app=json.loads((src/'apps'/name/'app.json').read_text())
        assert 'Adobe '+app['adobe'] in html
        assert f'href="apps/{name}/"' in html
        assert (out/'apps'/name/'snippets/eframe/inline0.js').exists()
    archive,_,_=fixture('bad',build.ROOT)
    try: build.install(archive,'wrong',out)
    except ValueError: pass
    else: raise AssertionError('hash')
    print('Alle sechs App-Pfade und Prüfsummentest OK')
