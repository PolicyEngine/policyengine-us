from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_premium import (
    assessment,
)


class medicaid_worker_buy_in_premium_basis(Variable):
    entity = Person
    value_type = float
    label = "Monthly Medicaid worker buy-in assessment before billing protections"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Monthly recurring assessment before review protections and initial "
        "waivers. Report the agency amount when projected income, credits or "
        "state budget exclusions differ from the model defaults."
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

    def formula(person, period, parameters):
        return assessment(person, period, parameters)
