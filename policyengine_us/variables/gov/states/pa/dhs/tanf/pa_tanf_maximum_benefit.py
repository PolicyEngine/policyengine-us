from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.pa.dhs.tanf.income.pa_tanf_gross_unearned_income import (
    receives_ssi,
)


class pa_tanf_maximum_benefit(Variable):
    value_type = float
    entity = SPMUnit
    label = "Pennsylvania TANF maximum benefit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        "https://www.pacodeandbulletin.gov/Display/pacode?file=/secure/pacode/data/055/chapter183/chap183toc.html",
        "https://www.law.cornell.edu/regulations/pennsylvania/55-Pa-Code-SS-183-53",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.pa.dhs.tanf
        household = spm_unit.household

        county_group = household("pa_tanf_county_group", period)
        size = spm_unit("spm_unit_size", period) - spm_unit.sum(
            receives_ssi(spm_unit.members, period)
        )
        size -= spm_unit.sum(spm_unit.members("pa_tanf_excluded_relative", period))

        max_size = p.max_family_size_in_table
        capped_size = np.clip(size, 1, max_size).astype(int)

        benefit = p.family_size_allowance.amount[county_group][capped_size]

        additional_people = max_(size - max_size, 0)
        additional_benefit = (
            additional_people * p.family_size_allowance.additional_person
        )

        return where(size > 0, benefit + additional_benefit, 0)
