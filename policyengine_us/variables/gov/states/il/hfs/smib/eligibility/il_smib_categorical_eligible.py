from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    full_benefit_medicaid_enrolled,
)


class il_smib_categorical_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Illinois SMIB categorical eligibility"
    definition_period = MONTH
    documentation = (
        "Eligible for SMIB through AABD or TANF cash assistance, "
        "or through SSI receipt with full AABD Medicaid coverage."
    )
    reference = (
        "https://www.ilga.gov/commission/jcar/admincode/089/089001200D00700R.html",
        "https://www.dhs.state.il.us/page.aspx?item=18685",
        "https://www.dhs.state.il.us/page.aspx?item=18693",
        "https://www.dhs.state.il.us/page.aspx?item=18694",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        # AABD recipient
        is_aabd = person("il_aabd_eligible_person", period)
        in_tanf_case = person("il_tanf_payment_eligible_parent", period) | person(
            "il_tanf_payment_eligible_child", period
        )
        # Active enrollment includes authorized zero-grant months (PM 22-07-02-b).
        enrolled = person.spm_unit("is_tanf_enrolled", period)
        takes_up = person.spm_unit("takes_up_tanf_if_eligible", period.this_year)
        paid = person.spm_unit("il_tanf", period) > 0
        is_tanf = in_tanf_case & (enrolled | (takes_up & paid))
        # 89 Ill. Adm. Code 120.70(b)(1)(C) requires SSI in the buy-in month.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # Illinois applies its 209(b) AABD criteria to the SSI Medicaid group.
        year = period.this_year
        category = person("medicaid_category", year)
        categories = category.possible_values
        aabd_category = (category == categories.SSI_RECIPIENT) | (
            category == categories.SENIOR_OR_DISABLED
        )
        aabd_medicaid = aabd_category & full_benefit_medicaid_enrolled(person, year)
        return is_aabd | is_tanf | (receives_ssi & aabd_medicaid)
