from policyengine_us.model_api import *


class mn_medicaid_ltss_is_short_term_return_home(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Minnesota Medicaid LTSS certified short-term return home (<= 3 months)"
    documentation = (
        "Whether a single Minnesota institutional resident with no community "
        "spouse is certified likely to return home within three months, "
        "qualifying for the 100% FPG home maintenance allowance under Minn. "
        "Stat. § 256B.0575 subd. 1(a)(4) and MN DHS EPM 2.4.2.5.1."
    )
    reference = ("https://www.revisor.mn.gov/statutes/cite/256B.0575",)
    default_value = False

    def formula(person, period, parameters):
        return False
