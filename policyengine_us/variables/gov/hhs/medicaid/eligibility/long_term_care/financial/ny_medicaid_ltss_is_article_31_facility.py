from policyengine_us.model_api import *


class ny_medicaid_ltss_is_article_31_facility(Variable):
    value_type = bool
    entity = Person
    label = "New York Medicaid LTSS Article 31 facility resident flag"
    definition_period = MONTH
    default_value = False
    documentation = "Whether a New York institutionalized resident resides in an Article 31 psychiatric care facility, developmental center, or related ICF receiving the $35 PNA rather than the $50 Article 28 nursing-facility PNA under 18 NYCRR § 360-4.9(a)(1)."
    reference = "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.9"

    def formula(person, period, parameters):
        return False
