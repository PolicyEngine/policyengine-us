from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_earned_income import (
    ssi_earned_income_before_nese_deduction,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _co_resident_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.ssi_couple_computation_applies import (
    ssi_facility_separates_spouses,
)


class or_ssp_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Oregon SSP countable income before deductions"
    definition_period = MONTH
    unit = USD
    reference = (
        # PDF pages 1-2, 5
        "https://ch461rules.odhs.oregon.gov/rules/461-001-0000.pdf#page=1",
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0030.pdf#page=2",
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0108.pdf#page=1",
        # PDF pages 2, 4
        "https://ch461rules.odhs.oregon.gov/rules/461-140-0040.pdf#page=2",
        # Effective 10-01-26; the 7-01-18 version in the history applies before.
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0120.pdf#page=1",
        "https://ch461rules.odhs.oregon.gov/historical/461-145-0120_history.pdf#page=1",
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0130.pdf#page=2",
        "https://ch461rules.odhs.oregon.gov/rules/461-150-0095.pdf#page=1",
        "https://ch461rules.odhs.oregon.gov/rules/461-110-0530.pdf#page=1",
    )
    documentation = "Includes SSI and countable earned and unearned cash income, before the general or earnings deductions. Earned income excludes salary-reduction health premiums, and a reported self-employment loss offsets other earned income in the financial group. Investment interest and dividends and income inaccessible due to incapacity are excluded. Other state exclusions and countable loan interest are not modeled."

    def formula(person, period, parameters):
        p = parameters(period).gov
        excluded = p.states["or"].odhs.ssp.excluded_income_sources
        # OAR 461-145-0120(5)(b) counts cafeteria plan benefits when taken as
        # cash. OAR 461-150-0095(2) deducts documented losses from other earned
        # income of the financial group. Modeled losses stand for documented
        # losses, and co-resident spouses share a budget outside facility separation,
        # with or without a residence.
        own = ssi_earned_income_before_nese_deduction(person, period, parameters)
        spouse = _co_resident_spouse_index(person, period.this_year)
        same_group = (spouse >= 0) & ~ssi_facility_separates_spouses(person, period)
        spouse_loss = min_(own[np.maximum(spouse, 0)], 0)
        earned = max_(own + where(same_group, spouse_loss, 0), 0)
        income = person("ssi", period) + earned
        for name in p.ssa.ssi.income.sources.unearned:
            if name not in excluded:
                income = income + max_(person(name, period), 0)
        # OAR 461-140-0040(5)(e)(D): income inaccessible due to incapacity is
        # unavailable, so it is not countable.
        inaccessible = max_(person("or_ssp_inaccessible_income", period), 0)
        return max_(income - inaccessible, 0)
