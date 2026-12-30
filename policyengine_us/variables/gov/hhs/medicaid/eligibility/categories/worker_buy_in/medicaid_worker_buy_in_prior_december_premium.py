from policyengine_us.model_api import *


class medicaid_worker_buy_in_prior_december_premium(Variable):
    entity = Person
    value_type = float
    unit = USD
    default_value = -1
    label = "Recurring Medicaid worker premium assessed in the previous December"
    definition_period = YEAR
    documentation = (
        "For a worker continuing into January, enter the previous assessment, "
        "including zero if applicable. Minus one means unknown. Exclude entry "
        "fees and one-time premium waivers."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=14",
        "https://khap.kdhe.ks.gov/KEESM/July_2026_Output/2000/2600/2664-Working-Healthy.htm",
        "https://regulations.justia.com/states/maine/10/144/chapter-332/part-7/section-144-332-7-6/",
        "https://www.revisor.mn.gov/statutes/2026/cite/256B.057#stat.256B.057.9",
        "https://bfa.wv.gov/media/40020/download?inline#page=2149",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-511-1250",
        "https://www.law.cornell.edu/regulations/massachusetts/130-CMR-506-011",
    )
