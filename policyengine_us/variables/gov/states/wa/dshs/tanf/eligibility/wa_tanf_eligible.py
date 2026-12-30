from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_left_out_for_school,
    get_wa_pregnancy_partner,
    get_wa_ssi_applies,
)


class wa_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington TANF eligible"
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0020",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("wa_tanf_demographic_eligible", period)
        # Somebody on SSI isn't in the unit (WAC 388-408-0020(1)(d)), so that
        # person's status doesn't make the others eligible.
        person = spm_unit.members
        has_tanf_eligible_immigrant = spm_unit.any(
            person("wa_tanf_immigration_status_eligible", period)
            & ~get_wa_ssi_applies(person, period, parameters)
            & ~get_wa_left_out_for_school(person, period, parameters)
            & ~get_wa_pregnancy_partner(person, period, parameters)
        )
        show_all = spm_unit("wa_show_all_cash_assistance_programs", period)
        income_eligible = spm_unit("wa_tanf_income_eligible", period)
        resources_eligible = spm_unit("wa_tanf_resources_eligible", period)
        return (
            demographic_eligible
            & (has_tanf_eligible_immigrant | show_all)
            & income_eligible
            & resources_eligible
        )
