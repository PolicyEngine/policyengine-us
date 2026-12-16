from policyengine_us.model_api import *


class fl_medicaid_family_medically_needy_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Florida's family-related Medicaid medically needy financial test"
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2026/409.904",
        # PDF pages 32-36,38-42,45-50,53-57
        "https://www.medicaid.gov/medicaid/spa/downloads/FL-25-0011.pdf#page=32",
        "https://www.law.cornell.edu/cfr/text/42/435.831#i_3",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-707",
        "https://www.myflfamilies.com/documents/Family-Related%20Medicaid%20Program%20Fact%20Sheet%20%28October%202025%29.pdf#page=5",
        # PDF pages 38,41-46
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=38",
    )

    def formula_2014_01_01(person, period, parameters):
        # MAGI groups have no resource test. Qualifying bills count for the
        # applicant's filing unit and coverage starts the day the share is met.
        expenses = person("medicaid_family_medically_needy_expenses", period)
        share = person("fl_medicaid_family_medically_needy_share_of_cost", period)
        return expenses >= share
