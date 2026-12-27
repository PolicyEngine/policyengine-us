from policyengine_us.model_api import *
from policyengine_core.periods import period as period_
from policyengine_us.tools.parameters import _change_list_parameter


def use_non_refundable_eitc_portion(parameters):
    # Later credits also read this list to find the tax still available.
    # Keep the EITC's place, but charge only its nonrefundable portion.
    _change_list_parameter(
        parameters.gov.states.ut.tax.income.credits.non_refundable,
        lambda credits: [
            "ut_non_refundable_eitc" if credit == "ut_eitc" else credit
            for credit in credits
        ],
    )
    return parameters


def create_ut_fully_refundable_eitc() -> Reform:
    """
    Utah Fully Refundable EITC Reform

    Converts the Utah EITC from a nonrefundable credit to a fully refundable
    credit for ALL filers, including childless filers. This is different from
    the existing ut_refundable_eitc reform which only makes it refundable for
    families with young children.
    """

    class ut_fully_refundable_eitc(Variable):
        value_type = float
        entity = TaxUnit
        label = "Utah fully refundable EITC"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.UT

        def formula(tax_unit, period, parameters):
            # Use the potential (uncapped) UT EITC so the full credit is paid
            # as a refund; `ut_eitc` is capped at tax liability and would zero
            # out the credit for the low-liability filers refundability is
            # meant to help. `ut_eitc_potential` still applies the W-2 wages
            # cap mandated by Utah Code § 59-10-1044.
            return tax_unit("ut_eitc_potential", period)

    class ut_eitc(Variable):
        value_type = float
        entity = TaxUnit
        label = "Utah Earned Income Tax Credit"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.UT
        reference = "https://le.utah.gov/xcode/Title59/Chapter10/59-10-S1044.html?v=C59-10-S1044_2022050420220504"

        def formula(tax_unit, period, parameters):
            # state_eitc reports this: the credit that current law allows.
            # The normal formula subtracts the credits listed before ut_eitc.
            # This reform takes ut_eitc off the list, so that formula would
            # subtract every credit. The EITC is first in the normal list, so
            # only the tax before credits limits it.
            return min_(
                tax_unit("ut_eitc_potential", period),
                tax_unit("ut_income_tax_before_non_refundable_credits", period),
            )

    class ut_non_refundable_eitc(Variable):
        value_type = float
        entity = TaxUnit
        label = "Utah nonrefundable EITC"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.UT

        def formula(tax_unit, period, parameters):
            # Reform makes EITC fully refundable, so nonrefundable portion is 0
            return 0

    class ut_refundable_credits(Variable):
        value_type = float
        entity = TaxUnit
        label = "Utah refundable credits"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.UT
        adds = None

        def formula(tax_unit, period, parameters):
            credits = parameters(period).gov.states.ut.tax.income.credits.refundable
            return add(tax_unit, period, credits) + tax_unit(
                "ut_fully_refundable_eitc", period
            )

    class reform(Reform):
        def apply(self):
            self.update_variable(ut_fully_refundable_eitc)
            self.update_variable(ut_eitc)
            self.update_variable(ut_non_refundable_eitc)
            self.modify_parameters(use_non_refundable_eitc_portion)
            self.update_variable(ut_refundable_credits)

    return reform


def create_ut_fully_refundable_eitc_reform(parameters, period, bypass: bool = False):
    if bypass:
        return create_ut_fully_refundable_eitc()

    p = parameters.gov.contrib.states.ut.child_poverty_impact_dashboard.eitc

    reform_active = False
    current_period = period_(period)

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_ut_fully_refundable_eitc()
    else:
        return None


ut_fully_refundable_eitc = create_ut_fully_refundable_eitc_reform(
    None, None, bypass=True
)
