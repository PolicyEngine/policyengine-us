from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class nj_public_employment_excluded_from_temporary_disability_insurance(Variable):
    value_type = bool
    entity = Person
    label = "New Jersey public employment excluded from temporary disability insurance"
    documentation = (
        "Select true only if all wages are from public employers outside New "
        "Jersey temporary disability insurance. This flag can carry forward, "
        "so enter it again after changing jobs, using false for covered work. "
        "A reported excluded wage amount, including zero, overrides the flag "
        "for that year. Family leave contributions remain due."
    )
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.NJ
    reference = (
        "https://www.nj.gov/labor/myleavebenefits/employer/index.shtml",
        # PDF pages 61-62, N.J.S.A. 43:21-7(d)(1)(G)(i) disability and (ii) family leave.
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=61",
    )


class nj_excluded_public_disability_wages(Variable):
    value_type = float
    entity = Person
    label = "Public wages excluded from New Jersey temporary disability insurance"
    documentation = (
        "Enter the portion of this year's employment income from public jobs "
        "outside temporary disability insurance, such as a nonparticipating "
        "town job. Do not include State pay or pay from towns that elected "
        "coverage. Enter the amount each year. Zero means all pay is covered. "
        "Leave blank or enter -1 to use the all-pay exclusion flag instead."
    )
    definition_period = YEAR
    unit = USD
    default_value = -1
    defined_for = StateCode.NJ
    reference = (
        # Temporary Disability Benefits Law, N.J.S.A. 43:21-27(a)(1).
        "https://www.nj.gov/labor/myleavebenefits/assets/pdfs/tdi_law.pdf#page=7",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=61",
    )


def covered_disability_wages(person, period, wage_base):
    all_excluded = person(
        "nj_public_employment_excluded_from_temporary_disability_insurance", period
    )
    fallback = where(all_excluded, 0, wage_base)
    name = "nj_excluded_public_disability_wages"
    if not has_input_for_period(person.simulation, name, period):
        return fallback
    # An exact-year input array can still contain missing entries for other workers.
    excluded = person(name, period)
    remaining = max_(0, person("employment_income", period) - excluded)
    return where(
        excluded < 0,
        fallback,
        where(excluded == 0, wage_base, min_(remaining, wage_base)),
    )


class nj_temporary_disability_insurance_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "New Jersey temporary disability insurance taxable wages"
    documentation = (
        "Wages subject to New Jersey temporary disability insurance "
        "contributions, including federal pre-tax payroll deductions."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.NJ

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.tax.payroll.temporary_disability_insurance
        wages = max_(0, person("employment_income", period))
        return min_(
            covered_disability_wages(person, period, wages), p.taxable_wage_base
        )
