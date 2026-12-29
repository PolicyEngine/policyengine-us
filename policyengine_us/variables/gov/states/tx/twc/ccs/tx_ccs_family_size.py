from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


def ccs_monthly_smi(spm_unit, period, parameters):
    # TWC moves to the new state median income each October 1, so read the
    # figure at this month, not the year's hhs_smi (WD Letter 15-26, p. 2).
    size = max_(spm_unit("tx_ccs_family_size", period), 1)
    state = spm_unit.household("state_code_str", period.this_year)
    return smi(size, state, period, parameters) / MONTHS_IN_YEAR


class tx_ccs_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Texas CCS size of the applicant's family"
    defined_for = StateCode.TX
    # 40 TAC §§809.2(14)–(15), 809.19(a)(4), 809.50(e), PDF pages 6–7, 20 and 33
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=6"

    def formula(spm_unit, period):
        person = spm_unit.members
        return where(
            spm_unit.any(person("tx_ccs_teen_parent_applicant", period)),
            spm_unit.sum(person("tx_ccs_family_member", period)),
            spm_unit("spm_unit_size", period.this_year),
        )
