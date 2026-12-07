from policyengine_us.model_api import *


class wv_medicaid_ltss_infrequent_earned_overlapping_census_wages(Variable):
    value_type = float
    entity = Person
    label = (
        "West Virginia Medicaid LTSS infrequent/irregular earned income "
        "overlapping disregarded Census Bureau wages"
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Portion (in USD) of medicaid_ltss_infrequent_or_irregular_earned_income "
        "that is already included in wv_medicaid_ltss_census_bureau_wages, so the "
        "same Census Bureau wage payment is never excluded twice under CMS-approved "
        "SPA WV-25-0003 p. 94 and 20 C.F.R. § 416.1112(c)(2) / SSA POMS SI 00820.500. "
        "When unspecified (-1), conservatively treats Census Bureau wages as "
        "overlapping reported infrequent/irregular earned income; set to 0 when "
        "the infrequent/irregular earned income is completely separate from "
        "Census Bureau wages. Month-scoped (resets to -1 in unspecified months)."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/spa/downloads/WV-25-0003.pdf#page=94",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820500",
    )

    def formula(person, period, parameters):
        return np.full(person.count, -1.0, dtype=np.float32)
