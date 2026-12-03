from pathlib import Path
import numpy as np
import pytest
from PIL import Image, ImageFilter, ImageEnhance
from app.services.dark_product_quality import dark_product_recheck, refine_dark_flag, RECHECK_FLAG
from m3_cv.quality import quality_report
from app.config import Settings
from app.enums import ReviewState, Severity

CROP = Path(__file__).resolve().parents[1] / 'evidence/frontend_integration/rowan_screenshot_product_crop.jpg'
DARK = 'IMAGE_LOW_BRIGHTNESS'


def test_original_foreground_dark_false_positive_rechecked():
    with Image.open(CROP) as im:
        assert 'TOO_DARK' in quality_report(im)['flags']
        assert dark_product_recheck(im)
    assert refine_dark_flag(CROP, [DARK], 'black', .98) == [RECHECK_FLAG]


@pytest.mark.parametrize('kind', ['underexposed', 'clipped', 'flat', 'lowres', 'no_background'])
def test_negative_cases_keep_dark_flag(tmp_path, kind):
    with Image.open(CROP) as im:
        im = im.convert('RGB')
        if kind == 'underexposed':
            im = ImageEnhance.Brightness(im).enhance(.25)
        elif kind == 'clipped':
            a = np.asarray(im).copy(); a[a.max(-1)<70] = 0; im = Image.fromarray(a)
        elif kind == 'flat':
            a = np.asarray(im).copy(); a[(a<240).any(-1)] = 20; im = Image.fromarray(a)
        elif kind == 'lowres':
            im = im.resize((40, 40))
        else:
            im = Image.new('RGB',(226,237),(22,22,22))
        path = tmp_path / 'case.png'; im.save(path)
        assert not dark_product_recheck(im)
        assert refine_dark_flag(path, [DARK], 'black', .98) == [DARK]


@pytest.mark.parametrize('other', ['IMAGE_BLUR','IMAGE_LOW_RESOLUTION','IMAGE_UNREADABLE','IMAGE_TOO_BRIGHT'])
def test_other_quality_flags_never_bypassed(other):
    assert refine_dark_flag(CROP,[DARK,other],'black',.98) == sorted([DARK,other])


@pytest.mark.parametrize('color,conf', [('blue',.99),('black',.89),(None,None)])
def test_unsupported_or_low_confidence_color_not_exempt(color,conf):
    assert refine_dark_flag(CROP,[DARK],color,conf)==[DARK]


def test_no_dark_flag_unchanged():
    assert refine_dark_flag(CROP,['IMAGE_BLUR'],'black',.98)==['IMAGE_BLUR']


def test_unreadable_recheck_fails_closed(tmp_path):
    assert refine_dark_flag(tmp_path/'missing.png',[DARK],'black',.98)==[DARK]


def test_approved_profile_routing_values_unchanged(monkeypatch):
    monkeypatch.setenv('SMARTLISTING_REVIEW_POLICY','M4_APPROVED')
    p=Settings().review_policy
    assert p.policy_status=='M4_APPROVED'
    assert p.route(Severity.NONE,False)==ReviewState.READY
    assert p.route(Severity.NONE,True)==ReviewState.NEEDS_REVIEW
    assert p.route(Severity.NONE,False,n_missing=1)==ReviewState.NEEDS_REVIEW
    assert p.route(Severity.MAJOR,False,n_major=1)==ReviewState.NEEDS_REVIEW
    assert p.route(Severity.MAJOR,False,n_major=2)==ReviewState.HIGH_PRIORITY
    assert p.route(Severity.CRITICAL,False)==ReviewState.HIGH_PRIORITY
