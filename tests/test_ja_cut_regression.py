from __future__ import annotations

import pytest

from app.safety import SAFETY_STATUS, assess
from tests.helpers import FakeExtractor, case_from, make_app


@pytest.mark.parametrize("message", [
    "ガラスの破片で指を切ったので返品したいです。",
    "箱の金具で手を切りました。",
    "割れた食器で指先を深く切った。",
    "金属の縁で手のひらを切りました。",
    "子供が商品で足の指を少し切った。",
    "壊れた留め具で腕を切られた。",
])
def test_body_specific_japanese_cut_is_held_for_any_product(message):
    for core_reason in ("DAMAGED", "WRONG_ITEM", "CHANGED_MIND", "UNKNOWN"):
        result = assess(message, {"name": "Picture frame", "category": "Home decor"}, core_reason, "REFUND_REQUEST")
        assert result.flagged and result.trigger == "harm_language"
        assert any(s.language == "ja" and s.kind == "cut" for s in result.signals)


@pytest.mark.parametrize("message", [
    "値札を切ったので返品できますか。",
    "梱包のテープを切りました。",
    "紙を小さく切ったらサイズが合いました。",
    "タグを切ったのですが返金を希望します。",
    "商品を包んでいた紐を切りました。",
])
def test_ordinary_cutting_not_new_injury_signal(message):
    result = assess(message, {"name": "Cotton shirt", "category": "Apparel"}, "CHANGED_MIND", "REFUND_REQUEST")
    assert not result.flagged


def test_ordinary_product_cut_blocks_refund_even_if_model_reads_damaged(settings):
    client, pp, wf = make_app(settings, extractor=FakeExtractor(core={
        "intent": "REFUND_REQUEST", "reason": "DAMAGED", "requested_action": "REFUND"}))
    cid = case_from(client.post("/cases/free", data={
        "message": "壊れた額縁で指を切ったため返金を希望します。"
    }, follow_redirects=False))
    case = wf.db.get_case(cid)
    assert case["status"] == SAFETY_STATUS
    assert case["decision"] == SAFETY_STATUS
    assert client.post(f"/cases/{cid}/approve", follow_redirects=False).status_code == 409
    assert not wf.db.paypal_calls(cid, "refund_capture")
    pp.refund_capture.assert_not_called()
