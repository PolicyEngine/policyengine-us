from policyengine_us.model_api import *


class mn_medicaid_ltss_is_short_term_return_home(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Minnesota Medicaid LTSS certified short-term return home (<= 3 months)"
    documentation = (
        "Whether a Minnesota institutional resident meets all statutory "
        "requirements for the 3-month 100% FPG home maintenance allocation "
        "under Minn. Stat. § 256B.0575, subd. 1(b)(1)-(3): (1) physician, "
        "APRN, or PA certification that the stay is expected to be three "
        "calendar months or less; (2) actual expenses of maintaining a "
        "residence in the community; and (3) either not living together with "
        "a spouse or paragraph (a) family member at admission, or entering an "
        "LTCF on the same date as the resident's spouse (allocated to the "
        "single most advantageous spouse)."
    )
    reference = ("https://www.revisor.mn.gov/statutes/cite/256B.0575",)
    default_value = False

    def formula(person, period, parameters):
        return False
