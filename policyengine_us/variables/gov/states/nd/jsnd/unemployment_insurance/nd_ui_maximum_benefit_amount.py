from policyengine_us.model_api import *


class nd_ui_maximum_benefit_amount(Variable):
    documentation = """
    The most the claim can pay: the weekly benefit amount times
    nd_ui_max_weeks (N.D.C.C. § 52-06-05). For a claimant who falls short of
    nd_ui_meets_requalifying_test, both come from the wages left (§
    52-06-04(2)).
    """

    value_type = float
    entity = Person
    label = "North Dakota UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nd_ui_monetarily_eligible"
    reference = (
        "https://ndlegis.gov/cencode/t52c06.pdf#page=9",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=8",
    )

    def formula(person, period, parameters):
        return person("nd_ui_weekly_benefit_amount", period) * person(
            "nd_ui_max_weeks", period
        )
