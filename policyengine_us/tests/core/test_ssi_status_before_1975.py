"""SSI status entered for years before the model's age limit starts in 1975."""

from policyengine_us import Simulation


def _calculate(people):
    situation = {
        "people": {
            name: {
                "is_ssi_aged_blind_disabled": {"1974": True},
                "meets_ssi_resource_test": {"1974-01": True},
                "is_ssi_qualified_noncitizen": {"1974-01": False},
                "immigration_status": {"1974": "CITIZEN"},
                "ssi_in_public_institution_full_month": {"1974-01": False},
            }
            if entered
            else {}
            for name, entered in people.items()
        },
        "households": {name: {"members": [name]} for name in people},
    }
    return Simulation(situation=situation).calculate("is_ssi_eligible", "1974-01")


def test_entered_status_needs_no_age_limit():
    assert _calculate({"one": True}).tolist() == [True]


def test_person_without_an_entry_keeps_false_beside_another():
    assert _calculate({"one": True, "other": False}).tolist() == [True, False]
