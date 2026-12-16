from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea.income._ar_tea_income import (
    ssi_recipients,
)


class ar_tea_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arkansas TEA eligible"
    definition_period = MONTH
    reference = "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52628&subChapterID=230&subPartID=7992&titleID=20"
    defined_for = StateCode.AR

    def formula(spm_unit, period, parameters):
        income_eligible = spm_unit("ar_tea_income_eligible", period)
        resources_eligible = spm_unit("ar_tea_resources_eligible", period)
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        p = parameters(period).gov.states.ar.dhs.tea.payment_standard
        members = spm_unit.members
        excluded = p.excludes_ssi_recipients & ssi_recipients(members, period)
        demographic_eligible = demographic_eligible & (
            ~spm_unit.any(excluded)
            | spm_unit.any(
                members("is_person_demographic_tanf_eligible", period) & ~excluded
            )
        )
        # Must have at least one U.S. citizen or qualified immigrant
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        return (
            income_eligible
            & resources_eligible
            & demographic_eligible
            & immigration_eligible
        )
