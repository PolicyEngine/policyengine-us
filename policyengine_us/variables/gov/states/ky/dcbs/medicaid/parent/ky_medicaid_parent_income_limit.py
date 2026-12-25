from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class ky_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Kentucky Medicaid parent income limit"
    documentation = (
        "Income limit for Kentucky's parent and caretaker relative group (42 "
        "CFR 435.110) as a share of the federal poverty guideline, from the "
        "state's dollar table by household size."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = (
        "https://www.chfs.ky.gov/agencies/dms/spa/1FrontEndDocumnets.pdf#page=76",
        "https://www.chfs.ky.gov/agencies/dms/spa/1FrontEndDocumnets.pdf#page=211",
        "https://chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVB.pdf#page=106",
        "https://apps.legislature.ky.gov/law/kar/registers/40Ky_R_2013-14/05_Nov.pdf#page=32",
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/020/",
        "https://www.ecfr.gov/current/title-42/section-435.110",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ky.dcbs.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.KY, p, p.amount
        )
