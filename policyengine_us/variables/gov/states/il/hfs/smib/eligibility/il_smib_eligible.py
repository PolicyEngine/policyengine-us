from policyengine_us.model_api import *


class il_smib_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Illinois SMIB Buy-In Program eligible"
    definition_period = MONTH
    documentation = (
        "Eligible for Illinois Supplementary Medical Insurance Benefit "
        "(SMIB) Buy-In Program. The program pays Medicare Part B premiums "
        "for people who receive AABD or TANF cash assistance, receive SSI "
        "with full AABD Medicaid, or qualify as QMB, SLMB or QI under the "
        "Medicare Savings Program."
    )
    reference = (
        "https://www.ilga.gov/commission/jcar/admincode/089/089001200D00700R.html",
        "https://www.dhs.state.il.us/page.aspx?item=18685",
        "https://www.dhs.state.il.us/page.aspx?item=18693",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        # Must be Medicare eligible (or meet other SMIB criteria)
        is_medicare = person("is_medicare_eligible", period.this_year)
        # Check categorical eligibility (AABD, TANF, SSI)
        categorical_eligible = person("il_smib_categorical_eligible", period)
        # 89 Ill. Adm. Code 120.70(b)(1)(D)-(F): QMB, SLIB (SLMB), QI-1.
        msp_eligible = person("msp_eligible", period)
        return is_medicare & (categorical_eligible | msp_eligible)
