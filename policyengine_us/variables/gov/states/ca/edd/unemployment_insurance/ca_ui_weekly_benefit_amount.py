from policyengine_us.model_api import *


class ca_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "California UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        # CUIC § 1280(c), as enacted in 2002 Stats., 3rd Ex. Sess., Ch. 4, Sec. 1.
        # PDF pages 278-279
        "https://clerk.assembly.ca.gov/sites/clerk.assembly.ca.gov/files/archive/Statutes/2002/2002_Statutes_1667_Vol_6.pdf#page=278",
        # PDF pages 1-3
        "https://edd.ca.gov/siteassets/files/pdf_pub_ctr/de1101bt5.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.edd.unemployment_insurance.wba
        high_quarter_wages = person("ca_ui_high_quarter_wages", period)
        # Use the statutory table through $1,832.99. Above that amount,
        # round half of the average weekly high-quarter wages up to a
        # whole dollar and apply the maximum weekly benefit amount.
        formula_amount = np.ceil(
            high_quarter_wages * p.wage_replacement_rate / p.quarter_weeks
        )
        return where(
            high_quarter_wages >= p.formula_threshold,
            min_(formula_amount, p.max_amount),
            p.rate_table.calc(high_quarter_wages),
        )
