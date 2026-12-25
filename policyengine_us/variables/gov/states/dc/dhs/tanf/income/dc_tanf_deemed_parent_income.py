from policyengine_us.model_api import *


class dc_tanf_deemed_parent_income(Variable):
    value_type = float
    entity = Person
    label = "Income deemed from an excluded SSI parent for DC TANF"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11#(b)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.22#(b)(2)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.52#(c)",
    )

    # The first one-person payment amount is available in October 2016.
    def formula_2016_10_01(person, period, parameters):
        excluded_parent = person("dc_tanf_receives_ssi", period) & person(
            "is_parent", period
        )
        p = parameters(period).gov.states.dc.dhs.tanf
        earnings = max_(
            person("dc_tanf_gross_earned_income", period)
            - p.income.deductions.deemed_parent_earnings,
            0,
        )
        unearned = person("dc_tanf_gross_unearned_income", period)
        support = min_(
            person("child_support_received", period), p.income.deductions.child_support
        )
        # Reserve the one-person payment level before deeming any excess.
        excess = max_(earnings + unearned - support - p.standard_payment.amount["1"], 0)
        return where(excluded_parent, excess, 0)
