from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class ct_ssp_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Connecticut State Supplement to the Aged, Blind or Disabled"
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_319s.htm#sec_17b-600",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ct.html",
        "https://portal.ct.gov/dss/knowledge-base/articles/cash-assistance/state-supplement-cash-assistance",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm5---treatment-of-income-income-eligibility/5020_70.doc?rev=3f271fa01f00464a9433ec28a7a46140",
    )

    def formula(person, period, parameters):
        categorically_eligible = person("ct_ssp_categorically_eligible", period)
        resource_eligible = person("ct_ssp_resource_eligible", period)
        income_eligible = person("ct_ssp_income_eligible", period)
        otherwise_eligible = (
            categorically_eligible & resource_eligible & income_eligible
        )

        # Business losses can reduce gross income without stopping receipt.
        has_income_to_supplement = (
            (person("ct_ssp_gross_income", period) > 0)
            | (person("ssi", period) > 0)
            | (person("ssi_unearned_income", period) > 0)
            | (
                person(
                    "ssi_earned_income_deemed_from_ineligible_spouse_monthly", period
                )
                > 0
            )
            | (
                person(
                    "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
                )
                > 0
            )
        )

        # UPM 5020.70 C.2 and C.4 deem an eligible co-resident spouse's
        # applied income after that spouse's earnings and unearned disregards.
        spouse = _ssi_spouse_index(person, period.this_year)
        spouse_index = np.maximum(spouse, 0)
        countable_income = person("ct_ssp_countable_income", period)
        has_deemed_income = (
            (spouse >= 0)
            & otherwise_eligible[spouse_index]
            & (countable_income[spouse_index] > 0)
        )
        return otherwise_eligible & (has_income_to_supplement | has_deemed_income)
