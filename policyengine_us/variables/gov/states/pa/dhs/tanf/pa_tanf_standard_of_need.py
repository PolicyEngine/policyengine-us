from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.pa.dhs.tanf.income.pa_tanf_gross_unearned_income import (
    receives_ssi,
)


class pa_tanf_standard_of_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "Pennsylvania TANF standard of need"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        "http://services.dpw.state.pa.us/oimpolicymanuals/cash/168_Determining_Eligibility_and_Payment_Amount/168_Appendix_A.htm",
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

        standard = p.standard_of_need.amount[county_group][capped_size]

        additional_people = max_(size - max_size, 0)
        additional_amount = additional_people * p.standard_of_need.additional_person

        return where(size > 0, standard + additional_amount, 0)
