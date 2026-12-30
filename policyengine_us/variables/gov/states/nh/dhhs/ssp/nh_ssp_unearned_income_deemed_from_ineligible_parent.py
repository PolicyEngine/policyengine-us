from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ssp._nh_anb_child import (
    nh_anb_parental_income,
)


class nh_ssp_unearned_income_deemed_from_ineligible_parent(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire adult assistance income deemed from ineligible parents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NH
    reference = "https://gc.nh.gov/rules/state_agencies/he-w600.html"
    documentation = (
        "Monthly ANB parental income for blind applicants under 18. He-W "
        "652.03(f)-(h) deducts verified support from combined earnings and "
        "limits which siblings receive an allocation."
    )

    def formula(person, period, parameters):
        return nh_anb_parental_income(person, period, parameters)

    # First full month after the April 4, 2012 readoption of He-W 652.03.
    def formula_2012_05_01(person, period, parameters):
        # He-W 652.03(f)(2)(a) and 606.74(a)(1)-(2). Child support expenses
        # are legally mandated. Alimony may instead be a private agreement.
        child_support = max_(0, person("child_support_expense", period))
        alimony = max_(0, person("alimony_expense", period))
        verified = person("nh_ssp_alimony_is_verified", period.this_year)
        return nh_anb_parental_income(
            person,
            period,
            parameters,
            pooled_support=child_support.astype(np.float64) + verified * alimony,
        )
