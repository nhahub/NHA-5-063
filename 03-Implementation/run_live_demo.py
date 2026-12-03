"""Start an isolated REAL demo using the existing Windows virtual environments.
No external publishing, no downloads, no training. Ctrl+C stops both children.
"""
from pathlib import Path
import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import uuid

ROOT=Path(__file__).resolve().parent
PRIMARY_LLM="qwen3:4b-instruct"
BACKUP_LLM="qwen2.5:1.5b"


def python_for(component):
    p=ROOT/component/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    if not p.is_file(): raise RuntimeError(f'Missing existing environment: {p}')
    return str(p)


def check_port(port):
    with socket.socket() as s:
        try: s.bind(('127.0.0.1',port))
        except OSError as exc: raise RuntimeError(f'Port {port} is already in use; close the other service or choose another port.') from exc


def wait_health(proc,port,timeout=180):
    deadline=time.monotonic()+timeout
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    while time.monotonic()<deadline:
        if proc.poll() is not None: raise RuntimeError('Backend exited; inspect the messages above.')
        try:
            with opener.open(f'http://127.0.0.1:{port}/health',timeout=2) as r:
                health=json.load(r)
            if health.get('mode')=='REAL': return
        except (OSError,ValueError): pass
        time.sleep(1)
    raise RuntimeError('Backend health check timed out. Try --no-clip.')


def ollama_request(path, payload=None, timeout=5):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    data=json.dumps(payload).encode('utf-8') if payload is not None else None
    request=urllib.request.Request('http://127.0.0.1:11434'+path,data=data,headers={'Content-Type':'application/json'})
    with opener.open(request,timeout=timeout) as response:
        return json.load(response)


def prepare_language_model(preferred, *, warmup=True, request=None):
    """Use an installed model only. Failure leaves a functional offline assistant."""
    request=request or ollama_request
    try:
        tags=request('/api/tags',timeout=5)
        installed={m.get('name') or m.get('model') for m in tags.get('models',[]) if isinstance(m,dict)}
        model=preferred if preferred in installed else BACKUP_LLM if BACKUP_LLM in installed else None
        if not model:
            return None,'No supported local language model is installed.'
        if warmup:
            print('Preparing local language model: '+model,flush=True)
            response=request('/api/generate',{'model':model,'prompt':'','stream':False,'keep_alive':'30m',
                                              'options':{'num_ctx':2048}},timeout=50)
            if response.get('done') is not True: return None,'Language model warm-up did not complete.'
        return model,'Local language assistant ready.' if warmup else 'Local language assistant enabled (no warm-up).'
    except (OSError,ValueError,TypeError,AttributeError):
        return None,'Local language service unavailable; using product-aware offline guidance.'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--no-clip',action='store_true'); ap.add_argument('--no-llm',action='store_true')
    ap.add_argument('--technical',action='store_true',help='Local team-only view; do not share publicly.')
    ap.add_argument('--llm-model',choices=(PRIMARY_LLM,BACKUP_LLM),default=PRIMARY_LLM)
    ap.add_argument('--no-warmup',action='store_true',help='Skip optional model preload.')
    ap.add_argument('--backend-port',type=int,default=8001); ap.add_argument('--frontend-port',type=int,default=8502)
    a=ap.parse_args()
    if a.backend_port==a.frontend_port: ap.error('Use different ports.')
    for port in (a.backend_port,a.frontend_port):
        if not 1024<=port<=65535: ap.error('Ports must be between 1024 and 65535.')
        check_port(port)
    bp,fp=python_for('backend'),python_for('frontend')
    clip=ROOT/'backend/local_models/clip'
    use_clip=not a.no_clip and (clip/'model.safetensors').is_file()
    if not use_clip and not a.no_clip: print('CLIP weights missing: using stable primary vision only.',flush=True)
    runtime=ROOT/'demo_runs'/uuid.uuid4().hex[:12]; runtime.mkdir(parents=True)
    env=os.environ.copy(); env.update(SMARTLISTING_EXPERIMENTAL_VISION='1' if use_clip else '0',SMARTLISTING_CLIP_DIR=str(clip))
    children=[]
    try:
        children.append(subprocess.Popen([bp,'scripts/start_real.py','--port',str(a.backend_port),'--database',str(runtime/'demo.db'),'--uploads',str(runtime/'uploads')],cwd=ROOT/'backend',env=env))
        wait_health(children[0],a.backend_port)
        model,message=(None,'Language assistant using offline guidance.') if a.no_llm else prepare_language_model(a.llm_model,warmup=not a.no_warmup)
        print(message,flush=True)
        env.update(SMARTLISTING_API_URL=f'http://127.0.0.1:{a.backend_port}',SMARTLISTING_GUIDE_LLM_ENABLED='1' if model else '0',SMARTLISTING_GUIDE_LLM=model or a.llm_model,SMARTLISTING_TECHNICAL_VIEW='1' if a.technical else '0')
        children.append(subprocess.Popen([fp,'-m','streamlit','run','app.py','--server.port',str(a.frontend_port),'--server.address','127.0.0.1','--server.headless','true'],cwd=ROOT/'frontend',env=env))
        print(f'\nOpen http://127.0.0.1:{a.frontend_port} after Streamlit starts.\nIsolated demo data: {runtime}\nCtrl+C stops the demo.\n',flush=True)
        while all(p.poll() is None for p in children): time.sleep(1)
        raise RuntimeError('A demo service exited; see its log above.')
    except KeyboardInterrupt:
        print('Stopping demo...',flush=True)
    finally:
        for p in reversed(children):
            if p.poll() is None: p.terminate()
        for p in reversed(children):
            try: p.wait(timeout=8)
            except subprocess.TimeoutExpired: p.kill(); p.wait()

if __name__=='__main__': main()
