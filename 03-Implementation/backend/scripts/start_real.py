"""Start the frozen integrated model in REAL + SQLite mode, no training or download."""
import argparse,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=8000);p.add_argument('--database',type=Path,default=ROOT/'data/smartlisting_real.db');p.add_argument('--uploads',type=Path,default=ROOT/'data/uploads');a=p.parse_args()
    os.chdir(ROOT);sys.path.insert(0,str(ROOT))
    # Dedicated release launcher uses reproducible, explicit settings; no stale shell override.
    experimental = {k: os.environ[k] for k in ("SMARTLISTING_EXPERIMENTAL_VISION", "SMARTLISTING_CLIP_DIR") if k in os.environ}
    for key in list(os.environ):
        if key.startswith('SMARTLISTING_'):del os.environ[key]
    os.environ.update(SMARTLISTING_PROVIDER_MODE='REAL',SMARTLISTING_CV_FACTORY='app.providers.real_cv:M3CVProvider',SMARTLISTING_STORAGE_MODE='SQLITE',SMARTLISTING_SQLITE_PATH=str(a.database.resolve()),SMARTLISTING_IMAGE_UPLOAD_ROOT=str(a.uploads.resolve()),SMARTLISTING_CV_ARTIFACTS=str(ROOT/'cv_artifacts'),SMARTLISTING_REVIEW_POLICY='M4_APPROVED',SMARTLISTING_CROSS_MASTER_SEVERITY='CRITICAL',SMARTLISTING_TYPE_CONFIDENCE_THRESHOLD='0.70',SMARTLISTING_COLOR_CONFIDENCE_THRESHOLD='0.70')
    os.environ.update(experimental)
    print("Experimental vision:", "enabled (advisory only)" if os.getenv("SMARTLISTING_EXPERIMENTAL_VISION") == "1" else "disabled", flush=True)
    import uvicorn
    uvicorn.run('app.main:app',host='127.0.0.1',port=a.port,workers=1)
if __name__=='__main__':main()
