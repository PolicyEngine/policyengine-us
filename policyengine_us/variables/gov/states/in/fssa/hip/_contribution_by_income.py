from policyengine_us.model_api import MONTH, MONTHS_IN_YEAR, max_, where
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def contribution_by_income(tax_unit, period, parameters):
    """The household's POWER account contribution as a share of its income.

    None if the plan charged no share of income in any month of the year.
    """
    shares = [
        parameters(month).gov.states["in"].fssa.hip.power_account.income_share
        for month in period.get_subperiods(MONTH)
    ]
    if not any(share > 0 for share in shares):
        return None
    person = tax_unit.members
    enrolled = (
        person("is_hip_eligible_adult", period)
        & (
            person("is_adult_for_medicaid", period)
            | person("is_parent_for_medicaid", period)
        )
        & person("takes_up_medicaid_if_eligible", period)
    )
    # The plan leaves out people in another Medicaid group (terms, IV.2), and
    # pregnant women, American Indians and Alaska Natives owe nothing (terms,
    # IV.7.c, and footnote 10 of the evaluation report).
    status = person("immigration_status", period)
    # Table 2 of the report exempts a pregnancy and up to 60 days after it. Core
    # stores 0 days for everybody without an entry as soon as another home enters
    # a count (policyengine-core issue 810), so only an entered count is read.
    days = person("count_days_postpartum", period)
    entered = reported(person, "count_days_postpartum", period)
    pregnant = parameters(period).gov.hhs.medicaid.eligibility.categories.pregnant
    postpartum = person("under_60_days_postpartum", period) | (
        entered & (days < pregnant.postpartum_coverage["IN"])
    )
    exempt = (
        person("is_pregnant", period)
        | (person("current_pregnancies", period) > 0)
        | postpartum
        | person("is_ssi_recipient_for_medicaid", period)
        | person("is_american_indian_or_alaska_native_for_medicaid_ce", period)
        | (status == status.possible_values.UNDOCUMENTED)
    )
    adults = tax_unit.sum(enrolled & ~exempt)
    income = max_(tax_unit("medicaid_magi", period), 0) / MONTHS_IN_YEAR
    p = parameters(period).gov.states["in"].fssa.hip.power_account
    total = 0
    for share in shares:
        if share > 0:
            # The household's total is the share; each member owes the minimum.
            total = total + max_(share * income, p.income_share_minimum * adults)
    return where(adults > 0, total, 0)
