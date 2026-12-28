from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_deemed_income import (
    ssi_parental_deemed_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.ssi_ineligible_child_allocation_monthly import (
    ssi_child_allocation,
)
from policyengine_us.variables.gov.states.nh.dhhs.ssp._nh_anb_child import (
    nh_anb_child,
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
        "Monthly ANB parental deeming for applicants under 18, with the "
        "ineligible-child allocation limited to the siblings He-W 652.03(h) allows."
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_unearned_income_deemed_from_ineligible_parent"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR
        # He-W 652.03(g) deems to applicants under 18. Paragraph (h)
        # separately defines which siblings receive an allocation.
        recipients = nh_anb_child(person, period.this_year)
        siblings = person("nh_ssp_ineligible_child", period)
        allocations = (
            ssi_child_allocation(person, period, parameters, ineligible_child=siblings)
            * siblings
        )
        # New Hampshire counts the interest and dividends SSI excludes (Adult
        # Assistance Manual 411), so the parents' stay in the income deemed.
        return ssi_parental_deemed_income(
            person,
            period,
            parameters,
            allocations,
            unearned=person("ssi_gross_unearned_income", period),
            recipients=recipients,
            deeming_children=recipients,
            # He-W 652.03(f)(2) takes the "verified expenses as described in
            # He-W 606.74", court-ordered support among them, off the parents'
            # earned income.
            # NOTE: it combines their earnings first. Here each parent's
            # support takes no more than that parent's own earnings.
            support_off_unearned=False,
        )
