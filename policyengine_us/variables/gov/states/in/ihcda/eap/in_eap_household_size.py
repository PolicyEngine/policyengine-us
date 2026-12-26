from policyengine_us.model_api import *


class in_eap_household_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    label = "Indiana EAP eligible household size"
    defined_for = StateCode.IN
    reference = (
        # Sections 3.2-3.3 (pages 23-25) and Sections 4.4-4.5 (pages 29-30).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2026.pdf#page=23",
        # Sections 3.2-3.3 (pages 21-23) and Sections 4.4-4.5 (pages 27-28).
        "https://www.in.gov/ihcda/files/Indiana%20LIHEAP%20Intake%20and%20Operations%20Program%20Manual%20PY2027%20Final2.pdf#page=21",
    )

    def formula(spm_unit, period, parameters):
        # Section 3.2 counts everyone in the residence, so this adds up all of its SPM
        # units: unrelated roommates are in separate units. The units that stand alone
        # are in in_eap_separate_household. Changes in residence during the
        # three-month budget period are not modeled. Citizenship is approximated by the
        # existing qualified-status flag; SSN/document verification is not modeled.
        # Section 3.2 counts reported pregnancies through PY2026 only.
        p = parameters(period).gov.states["in"].ihcda.eap.eligibility
        person = spm_unit.members
        member = person("in_eap_household_member", period)
        qualified = person("is_citizen_or_legal_immigrant", period)
        pregnancies = person("current_pregnancies", period) * p.unborn_child_counted
        counted = member * (qualified + pregnancies)
        separate = spm_unit("in_eap_separate_household", period)
        residence = spm_unit.household.sum(counted * ~spm_unit.project(separate))
        return where(separate, spm_unit.sum(counted), residence)
