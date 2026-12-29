"""The paper must describe the actual runtime verification totals."""

import pytest

from tools.acg_exchange_build import check_runtime_in_pdf, runtime_sentence


def test_runtime_sentence_reports_unanimous_and_nonunanimous_verdicts():
    assert runtime_sentence(dict(accepted=2084, distinct=2084, observations=2532)) == (
        "It accepted all 2,084 distinct outputs among 2,532 successful or retained laps checked,"
    )
    assert runtime_sentence(dict(accepted=2083, distinct=2084, observations=2532)) == (
        "It accepted 2,083 of 2,084 distinct outputs among 2,532 successful or retained laps checked,"
    )
    with pytest.raises(AssertionError):
        runtime_sentence(dict(accepted=2085, distinct=2084, observations=2532))
    with pytest.raises(AssertionError):
        runtime_sentence(dict(accepted=2084, distinct=2084, observations=2083))


def test_runtime_preflight_reads_visible_pdf_text_and_rejects_conflicting_counts():
    text = runtime_sentence(dict(accepted=2083, distinct=2084, observations=2532))
    check_runtime_in_pdf(text.replace("successful", "success-\n ful"), text)
    with pytest.raises(AssertionError):
        check_runtime_in_pdf(
            "It accepted all 2,084 distinct outputs among 2,532 successful or retained laps checked,", text
        )
    with pytest.raises(AssertionError):
        check_runtime_in_pdf(text + " " + text, text)
    with pytest.raises(AssertionError):
        check_runtime_in_pdf(
            text + " It accepted all 2,084 distinct outputs among 2,532 successful or retained laps checked.", text
        )
    with pytest.raises(AssertionError):
        check_runtime_in_pdf(
            text + " It accepted all 2,084 distinct outputs among 2,532 successful or retained laps checked,", text
        )
