from policyengine_us.model_api import *


class mn_k12_education_credit_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Income tested by the Minnesota K-12 Education Credit"
    documentation = (
        "Adjusted gross income from 2023. For 2021 and 2022, Schedule M1ED "
        "tests household income, which adds Social Security and other items. "
        "The model adds the untaxed Social Security of the head and spouse "
        "and not the other items. Years before 2021 follow the 2021 rule, as "
        "the credit's other parameters do, and are unverified."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2025-02/m1ed_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2025-02/m1ed_22.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2025-02/m1ed-23.pdf",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.k12_education
        agi = tax_unit("adjusted_gross_income", period)
        if p.counts_untaxed_social_security:
            return agi + tax_unit("filer_tax_exempt_social_security", period)
        return agi
