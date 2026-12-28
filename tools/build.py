"""Build the portal from verified upstream web releases, using only Python 3."""
import hashlib, json, os, re, shutil, subprocess, tempfile, zipfile
from pathlib import Path, PurePosixPath
from html import escape
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
APPS = ['photocraft','vectorcraft','filmcraft','effectcraft','designcraft','pdfcraft']
def release(name, tmp):
    repo = 'https://github.com/storytold/' + name
    endpoint = 'https://api.github.com/repos/storytold/' + name + '/releases/latest'
    headers = {'User-Agent':'Creative-Suite-Pages'}
    if os.environ.get('GITHUB_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    with urlopen(Request(endpoint, headers=headers),timeout=45) as r:
        data = json.load(r)
    asset = next(a for a in data['assets'] if re.fullmatch(name+r'-web-v?[0-9.]+\.zip',a['name']))
    url = asset['browser_download_url']
    if not url.startswith(repo+'/releases/download/') or not url.endswith('/'+asset['name']):
        raise ValueError(url)
    archive = tmp / asset['name']
    subprocess.run(['curl','-fsSL','--proto','=https','--retry','3','--max-time','300','-o',str(archive),url],check=True)
    digest = asset.get('digest')
    if not digest:
        sums = next(a for a in data['assets'] if a['name']=='SHA256SUMS.txt')
        with urlopen(repo+'/releases/download/'+data['tag_name']+'/'+sums['name'],timeout=45) as r:
            digest = 'sha256:'+next(l.split()[0] for l in r.read().decode().splitlines() if l.endswith(' '+asset['name']))
    return archive,digest,data['tag_name']

def install(archive,digest,dest):
    with archive.open('rb') as f:
        if 'sha256:'+hashlib.file_digest(f,'sha256').hexdigest()!=digest:
            raise ValueError('SHA256 stimmt nicht: '+archive.name)
    with zipfile.ZipFile(archive) as z:
        prefix = next(s[:-10] for s in z.namelist() if re.fullmatch(r'([^/]+/)?index\.html',s))
        if sum(i.file_size for i in z.infolist())>900_000_000: raise ValueError('Paket zu groß')
        for info in z.infolist():
            if not info.filename.startswith(prefix) or info.is_dir(): continue
            path = PurePosixPath(info.filename[len(prefix):])
            if path.is_absolute() or '..' in path.parts or chr(92) in str(path): raise ValueError(path)
            target = dest/path
            target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(info) as src,target.open('xb') as f: shutil.copyfileobj(src,f)
    if not (dest/'index.html').is_file() or not any(dest.rglob('*.wasm')) or not any(dest.rglob('*.js')):
        raise ValueError('Webpaket unvollständig')

def repair_photo(apps):
    # Older PhotoCraft releases omitted eframe imports next to the app glue.
    folder=apps/'photocraft/app'
    glue=folder/'photocraft-web.js'
    if not glue.exists(): return
    for rel in set(re.findall(r"""['"]\./(snippets/eframe-[0-9a-f]+/inline[0-9]+\.js)['"]""",glue.read_text())):
        dest=folder/rel
        if dest.exists(): continue
        matches=list(apps.glob('*/'+rel))
        if not matches or len({p.read_bytes() for p in matches})!=1:
            raise ValueError('Kein eindeutiges eframe-Modul für '+rel)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(matches[0],dest)
        print('PhotoCraft: ergänzt aus',matches[0].relative_to(apps))

def build(fetch=release):
    out=ROOT/'dist'
    if out.exists(): shutil.rmtree(out)
    shutil.copytree(ROOT/'site',out)
    cards=[]
    versions={}
    with tempfile.TemporaryDirectory() as work:
        for index,name in enumerate(APPS):
            app=json.loads((ROOT/'apps'/name/'app.json').read_text())
            print('Baue',name,flush=True)
            archive,digest,tag=fetch(name,Path(work))
            install(archive,digest,out/'apps'/name)
            versions[name]=dict(version=tag,digest=digest)
            art=(ROOT/'apps'/name/'cover.svg').read_text()
            cards.append(f"""<article data-name="{name}" style="--ink:#{app['color']}">
            <a class="open" href="apps/{name}/" target="_blank" rel="noopener">
            <div class="art">{art}<b>{app['short']}</b></div>
            <div class="copy"><small>Alternative zu Adobe {app['adobe']}</small>
            <h2>{app['title']} <span>↗</span></h2><p>{app['task']}</p></div></a>
            <div class="foot"><a href="https://github.com/storytold/{name}" target="_blank" rel="noopener">GitHub · {escape(tag)}</a>
            <button type="button" aria-pressed="false" aria-label="{app['title']} als Favorit">☆</button></div></article>""")
    repair_photo(out/'apps')
    page=out/'index.html'
    page.write_text(page.read_text().replace('<!--cards-->',''.join(cards)))
    (out/'versions.json').write_text(json.dumps(versions,indent=2))
    if sum(f.stat().st_size for f in out.rglob('*') if f.is_file())>=1_000_000_000: raise ValueError('Pages-Größenlimit')
if __name__=='__main__': build()
