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
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parental_deeming_child import (
    monthly_child_status,
)


def nh_anb_child(person, period):
    """He-W 652.03(g), (q) cover applicants through their birthday month."""
    year = period.this_year
    child = person("age_in_month", period) < 18
    if period.start >= (2012, 5, 1):
        child = monthly_child_status(
            person, period, include_birthday=True, fallback=child
        )
    return child & person("is_blind", year) & person("takes_up_ssi_if_eligible", year)


def nh_anb_parental_income(person, period, parameters, *, pooled_support=None):
    """Apply the state child and income rules to the monthly parental budget."""
    name = "ssi_unearned_income_deemed_from_ineligible_parent"
    supplied = annual_input(person, period, name)
    # The adapter also returns zeros when the annual variable is disabled.
    # Keep those zeros, even though there is no input for the year.
    if supplied is not None and not has_input_for_period(
        person.simulation, name, period.this_year
    ):
        return supplied / MONTHS_IN_YEAR
    # He-W 652.03(g) and (q) set the applicant months. Paragraph (h)
    # separately defines which siblings receive an allocation.
    recipients = nh_anb_child(person, period)
    siblings = person("nh_ssp_ineligible_child", period)
    allocations = (
        ssi_child_allocation(person, period, parameters, ineligible_child=siblings)
        * siblings
    )
    # New Hampshire counts the interest and dividends SSI excludes (Adult
    # Assistance Manual 411), so the parents' stay in the income deemed.
    deemed = ssi_parental_deemed_income(
        person,
        period,
        parameters,
        allocations,
        unearned=person("ssi_gross_unearned_income", period),
        recipients=recipients,
        deeming_children=recipients,
        support_off_unearned=False,
        pooled_support=pooled_support,
    )
    if supplied is None:
        return deemed
    # Supplying an annual amount for one child fills the other rows with
    # zeros. Only a nonzero entry replaces that child's monthly calculation.
    return where(supplied != 0, supplied / MONTHS_IN_YEAR, deemed)
