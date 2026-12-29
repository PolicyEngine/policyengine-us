from policyengine_us.model_api import *


class assigned_nj_njhps(Variable):
    value_type = float
    entity = TaxUnit
    label = "Assigned New Jersey Health Plan Savings"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        # "New Jersey began offering a state subsidy to individual exchange
        # enrollees."
        "https://www.cms.gov/files/document/1332-ota-methodology-addendum-nj-pass-through.pdf#page=8",
        "https://www.nj.gov/getcoverednj/financialhelp/premiums/#:~:text=decreases%20the%20cost%20of%20premiums",
    )
    documentation = (
        "New Jersey Health Plan Savings for a tax unit that takes up "
        "Marketplace coverage, and zero otherwise. The subsidy lowers the "
        "premiums of people enrolled through Get Covered New Jersey, so an "
        "eligible tax unit that does not enroll gets nothing. Take-up is "
        "effective_takes_up_aca, as in assigned_aca_ptc. That includes tax "
        "units from 400% to 600% of the federal poverty line, whose only "
        "subsidy may be this one."
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("nj_njhps", period) * tax_unit("effective_takes_up_aca", period)
