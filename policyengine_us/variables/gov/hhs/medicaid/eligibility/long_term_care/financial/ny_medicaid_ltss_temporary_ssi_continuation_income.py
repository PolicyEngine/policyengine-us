from policyengine_us.model_api import *


class ny_medicaid_ltss_temporary_ssi_continuation_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "New York Medicaid LTSS temporary institutional SSI continuation payment (§ 1611(e)(1)(E)/(G))"
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly temporary institutional SSI continuation benefit under "
        "42 U.S.C. § 1382(e)(1)(E) or (G) excluded from New York chronic-care "
        "NAMI budgeting under 42 U.S.C. § 1396a(o) and 18 NYCRR "
        "§ 360-4.9(a)(5)(iii). Distinct from ordinary SSI receipt tagged in "
        "medicaid_ltss_ssi_income."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.9",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396a.htm",
    )

    def formula(person, period, parameters):
        return person.empty_array()
