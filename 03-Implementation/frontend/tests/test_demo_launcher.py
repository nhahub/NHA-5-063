from pathlib import Path
import importlib.util
import pytest

spec=importlib.util.spec_from_file_location('demo_launcher',Path(__file__).resolve().parents[2]/'run_live_demo.py')
launcher=importlib.util.module_from_spec(spec); spec.loader.exec_module(launcher)


def test_primary_warmed_only_once_without_download():
    calls=[]
    def fake(path,payload=None,timeout=None):
        calls.append((path,payload))
        if path=='/api/tags': return {'models':[{'name':launcher.PRIMARY_LLM},{'name':launcher.BACKUP_LLM}]}
        return {'done':True}
    m,status=launcher.prepare_language_model(launcher.PRIMARY_LLM,request=fake)
    assert m==launcher.PRIMARY_LLM and len(calls)==2 and calls[1][1]['keep_alive']=='30m'
    assert calls[1][1]['prompt']=='' and calls[1][1]['options']['num_ctx']==2048


def test_backup_if_primary_not_installed():
    def fake(path,payload=None,timeout=None):
        if path=='/api/tags': return {'models':[{'name':launcher.BACKUP_LLM}]}
        assert payload['model']==launcher.BACKUP_LLM
        return {'done':True}
    assert launcher.prepare_language_model(launcher.PRIMARY_LLM,request=fake)[0]==launcher.BACKUP_LLM


def test_no_supported_models_disables_llm():
    assert launcher.prepare_language_model(launcher.PRIMARY_LLM,request=lambda *a,**k:{'models':[]})[0] is None


def test_failed_warmup_offline_fallback():
    def fake(path,payload=None,timeout=None):
        if path=='/api/tags': return {'models':[{'name':launcher.PRIMARY_LLM}]}
        raise TimeoutError('cold model timeout')
    assert launcher.prepare_language_model(launcher.PRIMARY_LLM,request=fake)[0] is None


def test_no_warmup_skips_inference():
    def fake(path,payload=None,timeout=None):
        assert path=='/api/tags'; return {'models':[{'name':launcher.PRIMARY_LLM}]}
    assert launcher.prepare_language_model(launcher.PRIMARY_LLM,warmup=False,request=fake)[0]==launcher.PRIMARY_LLM
