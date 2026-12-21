from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.tax.income.deductions.itemized.ar_charitable_deduction_joint import (
    compute_ar_charitable_deduction,
)


class ar_charitable_deduction_indiv(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arkansas charitable deduction before separate-filer proration"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2019R%2FPublic%2FACT870.pdf#page=2",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR3_ItemizedDeduction.pdf",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        return tax_unit("charitable_deduction_before_floor", period)

    def formula_2026(tax_unit, period, parameters):
        # Form AR3 lines 31 and 32 add both spouses' line 25 amounts, so one
        # spouse's loss offsets the other's income before the ceilings apply.
        # ar_agi_indiv floors each column at zero, so restore a negative one.
        # A computed column is never negative, so keep any nonzero value,
        # including a supplied loss.
        person = tax_unit.members
        agi = person("ar_agi_indiv", period)
        claims_military_exemption = tax_unit(
            "ar_claims_military_service_income_exemption", period
        )
        waived_military_pay = where(
            tax_unit.project(claims_military_exemption),
            0,
            max_(person("military_service_income", period), 0),
        )
        net_income = (
            person("ar_gross_income_indiv", period)
            + waived_military_pay
            - person("ar_exemptions", period)
        )
        dependent = person("is_tax_unit_dependent", period)
        signed_agi = where(agi != 0, agi, where(dependent, 0, min_(0, net_income)))
        return compute_ar_charitable_deduction(
            tax_unit, period, parameters, tax_unit.sum(signed_agi)
        )
