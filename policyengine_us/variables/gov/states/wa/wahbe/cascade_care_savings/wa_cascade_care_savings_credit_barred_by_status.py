from policyengine_us.model_api import *


class wa_cascade_care_savings_credit_barred_by_status(Variable):
    value_type = bool
    entity = Person
    label = "Washington Cascade Care Savings member barred from the federal credit by immigration status"
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://www.wahbexchange.org/content/dam/materials/communications/policy/2026/Final_PY_2027_Cascade_Care_Savings_Policy.pdf#page=6",
        "https://www.wahbexchange.org/content/dam/materials/communications/legislative/2026/PY-2027-CCS-PMPM-MethodologyMemo.pdf#page=6",
    )

    def formula(person, period, parameters):
        status = person("immigration_status", period)
        statuses = status.possible_values
        qualifying_status = (status == statuses.NONIMMIGRANT) | (
            (status == statuses.ASYLUM_APPLICANT)
            & person("meets_aca_pending_asylum_requirements", period)
        )
        coverage = add(person, period, parameters(period).gov.aca.ineligible_coverage)
        filing = person.tax_unit("filing_status", period)
        return (
            qualifying_status
            & ~person("is_aca_ptc_immigration_status_eligible", period)
            & (coverage == 0)
            & ~person("wa_apple_health_expansion_eligible", period)
            & ~person("wa_apple_health_kids_eligible", period)
            & (filing != filing.possible_values.SEPARATE)
        )
