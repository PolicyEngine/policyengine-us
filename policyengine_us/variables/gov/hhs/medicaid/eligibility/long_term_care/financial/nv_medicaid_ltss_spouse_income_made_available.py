from policyengine_us.model_api import *


class nv_medicaid_ltss_spouse_income_made_available(Variable):
    value_type = float
    entity = Person
    label = (
        "Nevada spouse income actually made available to institutionalized applicant"
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly portion of the spouse's income actually made available to "
        "the Nevada institutionalized applicant under Nevada MAM E-210.3 "
        "(p. 4; note that income deposited into a joint bank account held by "
        "both spouses is NOT considered 'being made available' when dividing "
        "income). Callers must report only the applicant's own income "
        "(excluding spouse contributions) in gross income, the spouse's own "
        "income in medicaid_ltss_community_spouse_countable_income, and any "
        "actual spouse cash contribution here without duplicating it in gross "
        "income. Under E-210.3, this amount counts toward the applicant's "
        "countable income in both the name-on-check test and the Equal "
        "Division fallback. Defaults to 0 each month."
    )
    reference = "https://prod.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/E-200_MAABD_Budget_Methodology_Nov_24_ADA.pdf#page=4"

    def formula(person, period, parameters):
        return 0
