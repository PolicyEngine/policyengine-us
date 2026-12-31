from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import liheap_smi_limit
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class in_eap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Indiana EAP household eligibility"
    defined_for = StateCode.IN
    reference = (
        # Sections 3.1-3.2 (page 23), Section 4.4 (page 29), Section 8.3 (pages 69-70)
        # and Section 8.8 (pages 73-75).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2026.pdf#page=23",
        "https://uscode.house.gov/us/usc/t42/s8624/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["in"].ihcda.eap
        # Income is stored in 32 bits, which keep every cent below $131,072.
        income = np.round(spm_unit("in_eap_income", period).astype(np.float64), 2)
        limit = np.floor(spm_unit("in_eap_smi", period) * p.eligibility.income_limit)
        size = spm_unit("in_eap_household_size", period)
        # Truncating the four-person limit before adjusting for size matches
        # the PY2023 Section 8.3 annual column. Points still use in_eap_smi.
        max_size = p.eligibility.published_limit_max_size
        if max_size > 0:
            state = spm_unit.household("state_code_str", period)
            published_limit = liheap_smi_limit(
                size, state, p.eligibility.income_limit, period, parameters
            )
            limit = where((size > 0) & (size <= max_size), published_limit, limit)
        # 42 U.S.C. 8624(b)(2)(B) bars excluding a household on income below 110%
        # of the poverty guideline. The 60% SMI limit falls below that floor from
        # household size 15 in PY2025 and size 16 in PY2026 and PY2027.
        p_hhs = parameters(period).gov.hhs.liheap
        state_group = spm_unit.household("state_group_str", period)
        guideline = fpg(
            size, state_group, period, parameters, year_lag=p.eligibility.fpg_year_lag
        )
        # Income has to be below the floor, so a fraction of a cent rounds up. The
        # inner rounding removes the noise of the multiplication.
        floor = np.ceil(np.round(guideline * p_hhs.fpg_floor * 100, 4)) / 100
        # Section 4.4 permits an ineligible adult to apply for eligible household members.
        # Emancipated minors, residency duration, eviction writs, SSNs, and sanctions
        # cannot be determined here. Section 8.8 separates household eligibility from
        # whether each utility can receive a benefit; burden is checked in in_eap.
        # The eligible member can be anyone in the residence (Section 3.2), except where
        # SPM units stand alone, as in in_eap_household_size.
        person = spm_unit.members
        member = person("in_eap_household_member", period)
        qualified = person("is_citizen_or_legal_immigrant", period)
        separate = spm_unit("in_eap_separate_household", period)
        eligible_member = where(
            separate,
            spm_unit.any(member & qualified),
            spm_unit.household.any(member & qualified),
        )
        # Section 3.3 calls an exchange student "an ineligible applicant".
        exchange_student = person("in_eap_possible_exchange_student", period) & ~member
        resident = person("in_eap_resident_type", period)
        unstated = resident == resident.possible_values.NOT_STATED
        adult = person("age", period) >= p.eligibility.adult_age
        applicant = adult & (member | (unstated & ~exchange_student))
        return (
            eligible_member
            & spm_unit.any(applicant)
            & ((income <= limit) | (income < floor))
        )
