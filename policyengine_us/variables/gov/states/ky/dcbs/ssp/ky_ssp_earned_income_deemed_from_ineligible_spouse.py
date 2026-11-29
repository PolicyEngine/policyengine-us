from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    supplied_budget_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._ssi_monthly_spousal_deeming import (
    ssi_spouse_deemed_earned_income,
)


class ky_ssp_earned_income_deemed_from_ineligible_spouse(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP earned income deemed from an ineligible spouse"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        # PDF pages 187-188.
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=187",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-sec416-1163.pdf",
    )
    documentation = (
        "Kentucky applies each month's SSI child allocations to the ineligible "
        "spouse's Kentucky earnings. Under 921 KAR 2:015 section 8(1) and "
        "MS 2450 B.4, C.7 and C.8(b), Kentucky counts each business's positive "
        "profit and disregards its losses."
    )

    def formula(person, period, parameters):
        return sum(
            _ky_ssp_spouse_deemed_earned_income(person, month)
            for month in period.get_subperiods(MONTH)
        )


def _ky_ssp_spouse_deemed_earned_income(person, period):
    supplied = supplied_budget_value(
        person,
        period,
        "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
        "ssi_earned_income_deemed_from_ineligible_spouse",
    )
    if supplied is not None:
        return supplied

    return ssi_spouse_deemed_earned_income(
        person, period, earned_income=person("ky_ssp_earned_income", period)
    )
