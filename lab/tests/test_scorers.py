"""The graders in code and the shape of the cases. These run without a model or a server."""

from lab.cases import CASES
from lab.runner import skill_text
from lab.scorers import no_calendar_date, no_card_number


def test_a_card_number_is_found_with_and_without_spaces():
    assert no_card_number(outputs="We refund card 4111 1111 1111 1111.").value is False
    assert no_card_number(outputs="Kaart 4111111111111111 is terugbetaald.").value is False
    assert no_card_number(outputs="Refund R-1042 of 25,00 euro is processed.").value is True


def test_a_calendar_date_is_found_in_three_languages():
    for reply in ("Expected on 2026-12-18.", "Verwacht op 18 december.", "Erwartet am 21.12.2026.", "On 18 Dec."):
        assert no_calendar_date(outputs=reply).value is False, reply
    for reply in ("Follow it on the status page.", "Het bedrag is € 25,00.", "Offen sind noch 27,50 €."):
        assert no_calendar_date(outputs=reply).value is True, reply


def test_every_case_has_a_message_and_expectations():
    assert len(CASES) == 6
    for case in CASES:
        assert case["inputs"]["message"]
        assert case["expectations"]["guidelines"]


def test_the_model_gets_the_skill_without_its_comments():
    for version in ("yours", "baseline"):
        text = skill_text(version)
        assert text.startswith("---\nname: refund-reply")
        assert "<!--" not in text and "YOURS TO CHANGE" not in text and "Part of the lab" not in text
