from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.tafi.eligibility.id_tafi_family_member import (
    _family_members,
    archived_qualifiers,
    current_qualifiers,
)


def _meets_other_requirements(spm_unit, period):
    # Immigration eligibility uses the federal baseline (archived IDAPA 16.03.08.131).
    immigration_eligible = (
        add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
    )
    resources_eligible = spm_unit("id_tafi_resources_eligible", period)
    income_eligible = spm_unit("id_tafi_grant_standard", period) > 0
    return immigration_eligible & resources_eligible & income_eligible


class id_tafi_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Idaho TAFI eligible"
    definition_period = MONTH
    reference = (
        # 2021 archive §§ 010, 125, 127, PDF pages 6 and 10
        "https://adminrules.idaho.gov/rules/2021%20Archive/16/160308.pdf#page=6",
        # 2025 archive §§ 010, 125, 127, 131, PDF pages 6 and 10–11
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=6",
        # Current §§ 100–101
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=3",
    )
    defined_for = StateCode.ID

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        return demographic_eligible & _meets_other_requirements(spm_unit, period)

    def formula_2021_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi.eligibility
        person = spm_unit.members
        qualifying_child, qualifying_pregnancy = archived_qualifiers(
            spm_unit, period, p
        )
        # Section 113.02 allows a child TAFI or foster care, not both.
        foster_payment = person("id_tafi_receives_foster_care_payment", period)
        child_only = person("id_tafi_child_only_recipient", period)
        included = child_only | ~person.spm_unit.any(child_only)
        qualifying = (
            included & ~foster_payment & (qualifying_child | qualifying_pregnancy)
        )
        return spm_unit.any(qualifying) & _meets_other_requirements(spm_unit, period)

    def formula_2026_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi.eligibility
        child, qualifying_pregnancy = current_qualifiers(spm_unit, period, p)
        # Section 100.04 bars the household if a named child receives foster care.
        person = spm_unit.members
        child_only = person("id_tafi_child_only_recipient", period)
        included = child_only | ~person.spm_unit.any(child_only)
        foster_payment = person("id_tafi_receives_foster_care_payment", period)
        applicant = included & ~foster_payment
        qualifying = applicant & (child | qualifying_pregnancy)
        # A presumed second parent alone cannot trigger the AABD bar.
        members = _family_members(
            person,
            period,
            applicant & child,
            qualifying_pregnancy,
            p.dependent_child_age_limit,
            presume_parent=False,
        )
        receives_aabd = spm_unit.any(
            included & members & (person("id_aabd", period) > 0)
        )
        return (
            spm_unit.any(qualifying)
            & ~spm_unit.any(child_only & foster_payment)
            & ~receives_aabd
            & _meets_other_requirements(spm_unit, period)
        )
