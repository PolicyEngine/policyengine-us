from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.dc_ccsp_countable_income import (
    family_members,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    child_rule,
)


class dc_ccsp_qualified_need_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC Child Care Subsidy Program (CCSP) due to qualified need"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=8"

    def formula(spm_unit, period, parameters):
        return spm_unit.any(spm_unit.members("dc_ccsp_child_need", period))


class dc_ccsp_child_need(Variable):
    value_type = bool
    entity = Person
    label = "Qualified need for DC child care subsidies"
    definition_period = MONTH
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.ccsp.age_threshold
        spm_unit = person.spm_unit
        age = person("age_in_month", period)
        is_dependent = person("is_tax_unit_dependent", period)
        is_disabled = person("is_disabled", period)
        age_eligible = person("dc_ccsp_child_age_eligible", period)
        has_disabled_child = spm_unit.any(is_dependent & is_disabled & age_eligible)
        income_test_waived = child_rule(
            person,
            period,
            "dc_ccsp_income_test_waived",
            "dc_ccsp_child_income_test_waived",
        )
        # Policy manual 2.4.2.6, children of elder caregivers: an individual
        # with responsibility for the day-to-day care of the child who is "age
        # 62 or older or receive[s] Social Security disability benefits or
        # Supplemental Security Income payments". Include linked caregivers
        # alongside tax heads and spouses.
        is_elderly = age >= p.elderly
        receives_ssdi_or_ssi = (
            add(person, period, ["social_security_disability", "ssi"]) > 0
        ) | person("receives_ssi", period)
        caregiver = person("is_tax_unit_head_or_spouse", period) | person(
            "dc_ccsp_caregiver", period
        )
        # An adult whom section 2.5.5 leaves out of the family, such as a
        # grandparent beside the child's own parent, isn't responsible for the
        # child. Their income doesn't count, and their age waives nothing.
        in_family = family_members(spm_unit, period)
        has_elder_caregiver = spm_unit.any(
            caregiver & in_family & (is_elderly | receives_ssdi_or_ssi)
        )

        return has_disabled_child | income_test_waived | has_elder_caregiver
