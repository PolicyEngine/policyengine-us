from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_income_limit import (
    msp_annual_income,
    msp_annual_income_limit,
)


class is_qmb_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Qualified Medicare Beneficiary (QMB) eligible"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.123",
        "https://www.law.cornell.edu/cfr/text/42/406.20",
        "https://www.law.cornell.edu/cfr/text/42/406.26",
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1613#a",
    )

    def formula(person, period, parameters):
        # QMB requires income at or below 100% FPL
        p = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income

        # 42 CFR 435.123(b)(1) requires entitlement to Part A. Eligibility for
        # Medicare is enough for QMB: a person without premium-free Part A can
        # enroll in premium Part A (42 CFR 406.20(b)), and a state with a
        # Part A buy-in agreement must enroll a QMB applicant and pay that
        # premium (42 CFR 406.26(a)(3)). Group-payer states, where enrollment
        # waits for an enrollment period (42 CFR 406.21(c)(5)), are not
        # modeled.
        medicare_eligible = person("is_medicare_eligible", period.this_year)
        # QMB, SLMB and QI are federal Medicaid benefits, so the federal Medicaid
        # immigration test (42 U.S.C. 1396b(v), 8 U.S.C. 1611(a) and 1613(a))
        # applies. State-funded Medicaid coverage does not open them.
        immigration_eligible = person(
            "is_federal_medicaid_immigration_status_eligible", period.this_year
        )
        asset_eligible = person("msp_asset_eligible", period)

        qmb_income_limit = msp_annual_income_limit(
            person, period, parameters, p.qmb.fpl_limit
        )
        income_eligible = msp_annual_income(person, period) <= qmb_income_limit

        return (
            medicare_eligible & immigration_eligible & income_eligible & asset_eligible
        )
