from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    lis_residence_eligible,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class part_d_lis_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Income eligible for the Medicare Part D low-income subsidy"
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partD-subpart2-sec1395w-114.pdf#page=3",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=2",
        "https://secure.ssa.gov/poms.nsf/lnx/0603020055",
    )

    def formula_2006(person, period, parameters):
        in_state = lis_residence_eligible(person, period, parameters)
        if not in_state.any():
            return in_state

        p = parameters(period).gov.hhs.medicare.part_d.low_income_subsidy.eligibility
        family_size = person("part_d_lis_family_size", period)[in_state]
        state_group = person.household("state_group_str", period)[in_state]
        if period.start.year < 2017:
            guidelines = np.zeros(family_size.shape)
            for region in ("CONTIGUOUS_US", "AK", "HI"):
                amounts = np.asarray(getattr(p.historical_poverty_guidelines, region))
                size = np.clip(family_size, 1, 8)
                regional = amounts[size - 1] + max_(family_size - 8, 0) * amounts[8]
                guidelines = where(state_group == region, regional, guidelines)
        else:
            guidelines = fpg(family_size, state_group, period, parameters)
        application_month = person("part_d_lis_application_month", period)[in_state]
        months = 13 - np.clip(application_month, 1, 12)
        income_limit = p.income_limit * guidelines * months / MONTHS_IN_YEAR
        eligible = person.filled_array(False)
        eligible[in_state] = (
            person("part_d_lis_countable_income", period)[in_state] < income_limit
        )
        return eligible
