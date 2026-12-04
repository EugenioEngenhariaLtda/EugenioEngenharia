"""Append the reviewed blog update while retaining every current Hosting file.

Authentication uses FIREBASE_ACCESS_TOKEN from the existing deployment identity.
Tokens are never persisted or printed. No Firestore, Auth, Functions or other
Hosting sites are touched. Run validate.py/prepare.py before this script.
"""
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode
from concurrent.futures import ThreadPoolExecutor
import os,json,gzip,hashlib,argparse,time

BASE='https://firebasehosting.googleapis.com/v1beta1/'
SITE='project-ca4db302-698e-45b6-837'
ROOT=Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--build',type=Path,default=ROOT/'build');ap.add_argument('--publish',action='store_true');args=ap.parse_args()
    token=os.environ.get('FIREBASE_ACCESS_TOKEN','')
    if not token:raise SystemExit('Missing authenticated Firebase deployment access. No changes made.')
    def request(path,method='GET',body=None,raw=False):
        url=path if path.startswith('https://') else BASE+path
        assert url.startswith(BASE) or url.startswith('https://upload-firebasehosting.googleapis.com/upload/sites/'+SITE+'/'), 'Unexpected deployment endpoint'
        payload=body if raw else (json.dumps(body).encode() if body is not None else None)
        req=Request(url,data=payload,method=method,headers={'Authorization':'Bearer '+token,'Content-Type':'application/octet-stream' if raw else 'application/json'})
        try:
            with urlopen(req,timeout=90) as r:blob=r.read()
        except HTTPError as e:
            raise RuntimeError(f'Firebase operation failed with HTTP {e.code}; no credentials are included in this error.') from None
        return json.loads(blob) if blob and not raw else None
    def latest():
        releases=request('sites/'+SITE+'/releases?pageSize=1').get('releases',[])
        assert releases and releases[0].get('version',{}).get('name'),'No live Hosting version'
        return releases[0]
    def file_map(name):
        found={};page=''
        while True:
            result=request(name+'/files?'+urlencode({'pageSize':1000,**({'pageToken':page} if page else {})}))
            for f in result.get('files',[]):
                assert f.get('status')=='ACTIVE',('Non-active Hosting file',f.get('path'))
                found[f['path']]=f['hash']
            page=result.get('nextPageToken','')
            if not page:return found
    first=latest();old_name=first['version']['name'];old_version=request(old_name);old_files=file_map(old_name)
    assert '/index.html' in old_files and '/blog.html' in old_files,'Current site structure differs; no changes made.'
    public=args.build/'public';manifest=json.loads((args.build/'manifest.json').read_text())
    assert manifest['site_id']==SITE
    updates={};blobs={}
    for path in manifest['paths']:
        assert path in ('/blog.html','/sitemap.xml') or path=='/blog/eugeninho.css' or path.startswith('/blog/') or path.startswith('/images/blog/eugeninho/'),path
        raw=(public/path.lstrip('/')).read_bytes();compressed=gzip.compress(raw,mtime=0)
        digest=hashlib.sha256(compressed).hexdigest();updates[path]=digest;blobs[digest]=compressed
    assert len(updates)==17
    for path in updates:
        assert path not in old_files or path in ('/blog.html','/sitemap.xml'),('Would overwrite an unexpected existing file',path)
    desired={**old_files,**updates}
    summary={'site_id':SITE,'original_version':old_name,'original_release':first.get('name'),'preserved_files':len(old_files)-2,'updated_paths':sorted(updates),'original_blog_sha256':hashlib.sha256((args.build/'blog-original.html').read_bytes()).hexdigest(),'original_sitemap_sha256':hashlib.sha256((args.build/'sitemap-original.xml').read_bytes()).hexdigest()}
    (args.build/'deployment-plan.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print('Preflight passed:',len(old_files),'current files retained; 7 articles and 7 artwork assets prepared.')
    if not args.publish:
        print('Read-only preflight complete. No Hosting version created.');return
    # Existing configuration is copied byte-for-byte as data; the old GitHub
    # branch/configuration is deliberately not used for production.
    created=request('sites/'+SITE+'/versions','POST',{'config':old_version.get('config',{})})
    name=created['name'];assert name.startswith('sites/'+SITE+'/versions/')
    required=set();upload_url=None
    pairs=list(desired.items())
    for i in range(0,len(pairs),1000):
        result=request(name+':populateFiles','POST',{'files':dict(pairs[i:i+1000])})
        required.update(result.get('uploadRequiredHashes',[]));upload_url=result.get('uploadUrl',upload_url)
    assert required.issubset(blobs),'An unchanged live file unexpectedly needs uploading. Stop without releasing.'
    def upload(digest):request(upload_url+'/'+digest,'POST',blobs[digest],True)
    with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(upload,sorted(required)))
    final=request(name+'?updateMask=status','PATCH',{'status':'FINALIZED'})
    assert final.get('status')=='FINALIZED'
    actual=file_map(name);assert actual==desired,'Hosting manifest differs; stop without releasing.'
    for path,digest in old_files.items():
        if path not in ('/blog.html','/sitemap.xml'):assert actual[path]==digest,('Unrelated live file changed',path)
    assert latest()['version']['name']==old_name,'Production changed during preparation. Stop without releasing.'
    # Guard against a cached or concurrently changed blog page.
    with urlopen('https://www.eugenioengenharia.com.br/blog',timeout=40) as r:current=r.read()
    assert hashlib.sha256(current).hexdigest()==summary['original_blog_sha256'],'The blog changed during preparation. Stop without releasing.'
    with urlopen('https://www.eugenioengenharia.com.br/sitemap.xml',timeout=40) as r:current_sitemap=r.read()
    assert hashlib.sha256(current_sitemap).hexdigest()==summary['original_sitemap_sha256'],'The sitemap changed during preparation. Stop without releasing.'
    release=request('sites/'+SITE+'/releases?'+urlencode({'versionName':name}),'POST',{'message':'Blog: sete guias ilustrados Eugeninho explica — 04/12/2026'})
    assert release.get('version',{}).get('name')==name
    summary.update({'published_version':name,'release':release.get('name'),'release_time':release.get('releaseTime'),'uploaded_files':len(required),'total_files':len(actual)})
    (args.build/'deployment-result.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print('Published seven illustrated articles to https://www.eugenioengenharia.com.br/blog')
    print('Version:',name)

if __name__=='__main__':main()
