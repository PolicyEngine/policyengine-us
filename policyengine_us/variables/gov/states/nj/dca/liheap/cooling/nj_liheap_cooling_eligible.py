from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.dca.liheap.eligibility.nj_liheap_household_size import (
    qualified_members,
)


class nj_liheap_cooling_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "New Jersey LIHEAP medically necessary cooling eligibility"
    defined_for = StateCode.NJ
    reference = (
        # PDF pages 6, 13, 14.
        "https://www.nj.gov/dca/dhcr/offices/docs/FY2026%20LIHEAP%20Handbook%20.pdf#page=13",
        # PDF pages 6, 14, 15.
        "https://www.nj.gov/dca/dhcr/offices/docs/FY2027%20LIHEAP%20Handbook.pdf#page=14",
        # Section 3.1 (60% SMI) and section 3.3 (a doctor's note or a Utility
        # Critical Care Certification). PDF page 11.
        "https://liheapch.acf.gov/docs/2026/state-plans/NJ_Plan_2026.pdf#page=11",
        "https://liheapch.acf.gov/docs/2027/state-plans/NJ_Plan_2027.pdf#page=11",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-5-49-3-3",
    )
    documentation = (
        "Handbook 3.4 pays income-eligible households with medical evidence that a "
        "member's health will be seriously endangered unless the home is cooled. "
        "The benefit does not depend on the heating fuel or on a heating cost. The "
        "program is modeled from FY2022 (eligibility/in_effect). Both plans "
        "(sections 3.3 and 3.4) pay cooling depending on the availability of "
        "funds, and handbook 4.1.A takes applications first come, first served "
        "until June 30; the model assumes cooling funds are available. Payments "
        "of the cooling fuel by people outside the household, residence in other "
        "excluded institutional settings and striking members (handbook 2.2.3) "
        "deny the benefit but need inputs not available here. The SSI medical-"
        "facility flag approximates residence in a licensed medical facility. "
        "The model has no application date. The exclusion applies only if every "
        "member lives in a facility each month from October through June."
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nj.dca.liheap.eligibility
        person = spm_unit.members
        # Handbook 3.4.A: medical evidence that the health of at least one
        # household member is endangered. Non-qualified noncitizens are left
        # out of the HEA household (handbook 2.2.5), so the member must count
        # toward nj_liheap_household_size.
        qualified = qualified_members(person, period, parameters)
        medical_need = spm_unit.any(
            qualified & person("has_medical_need_for_cooling", period)
        )
        # Handbook 3.4.A.2: the household pays the cooling fuel supplier, pays
        # fuel charges by usage, or pays cooling costs within a single rent
        # charge. has_cooling_expense is a cooling cost apart from rent, which
        # covers the first two routes. Cooling in the rent reads
        # tenant_pays_utilities, as other cooling programs do, because
        # heat_expense_included_in_rent covers heat only and heat in the rent
        # does not put the electric (cooling) bill there.
        utilities_in_rent = ~spm_unit.household("tenant_pays_utilities", period) & (
            add(spm_unit, period, ["rent"]) > 0
        )
        # Handbook 3.4.A.3.I: public housing or a rent subsidy that includes all
        # cooling costs is denied, since subsidized rent is not an out-of-pocket
        # cooling cost. A subsidized household with its own cooling bill stays
        # eligible.
        subsidized = spm_unit(
            "receives_housing_assistance", period
        ) | spm_unit.household("is_in_public_housing", period)
        responsible = spm_unit("has_cooling_expense", period) | (
            utilities_in_rent & ~subsidized
        )
        # Handbook 3.4.A.3.IV.
        dependent_students_only = spm_unit.all(
            person("is_full_time_student", period)
            & person("is_tax_unit_dependent", period)
        )
        # Handbook 3.4.A.3.III excludes residents of licensed medical facilities.
        # Applications run from October through June (handbook 4.1.A).
        # For a January start, the fiscal year began the previous October.
        months_since_october = (period.start.month - 10) % MONTHS_IN_YEAR
        october = period.first_month.offset(-months_since_october)
        in_medical_facility = True
        for offset in range(9):
            month = october.offset(offset)
            in_medical_facility = in_medical_facility & spm_unit.all(
                person("ssi_lives_in_medical_treatment_facility", month)
            )
        size = spm_unit("nj_liheap_household_size", period)
        return (
            p.in_effect
            & medical_need
            & responsible
            & ~dependent_students_only
            & ~in_medical_facility
            & (size > 0)
            & spm_unit("nj_liheap_income_eligible", period)
        )
