from policyengine_us.model_api import *


class mn_msa_diet_excluded_setting(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Supplemental Aid residence excludes special diets"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/laws/2017/1/6/laws.2.20.0",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
    )
    documentation = (
        "Enter true for a nursing home, regional treatment center, or "
        "group residential housing facility (from July 2017, a setting "
        "authorized to receive Housing Support under chapter 256I). The "
        "Medicaid facility payment category is excluded automatically."
    )
