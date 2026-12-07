from policyengine_us.model_api import *


class nd_medicaid_ltss_is_short_term_return_home(Variable):
    value_type = bool
    entity = Person
    label = "North Dakota Medicaid LTSS <=6-month expected return home"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether the North Dakota institutional resident is expected to return "
        "home within 6 months and qualifies for the one-person 90%-FPL "
        "medically needy income level ($1,174 Jan-Mar 2026; $1,197 eff. Apr. "
        "1, 2026) instead of the institutional nursing-care/ICF-ID PNA under "
        "N.D. Admin. Code § 75-02-02.1-40(1)(b)(1) and Manual 510-05-85-40. "
        "Resets to False in unspecified months."
    )
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf",
        "https://www.nd.gov/dhs/policymanuals/51005/Content/510_05_85_40.htm",
    )

    def formula(person, period, parameters):
        return False
