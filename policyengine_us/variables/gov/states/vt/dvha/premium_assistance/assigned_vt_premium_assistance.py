from policyengine_us.model_api import *


class assigned_vt_premium_assistance(Variable):
    value_type = float
    entity = TaxUnit
    label = "Assigned Vermont Premium Assistance"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VT
    reference = (
        "https://legislature.vermont.gov/statutes/section/33/018/01812",
        # The federal credit is due only for months covered by a plan
        # enrolled in through an Exchange (36B(b)(2)(A) and (c)(2)(A)).
        "https://uscode.house.gov/us/usc/t26/s36B/#c-2-A",
    )
    documentation = (
        "Vermont Premium Assistance for a tax unit that takes up Marketplace "
        "coverage, and zero otherwise. 33 V.S.A. 1812(a)(2) reduces the "
        "premium contribution set by 26 U.S.C. 36B, and 1812(a)(3) offers the "
        "help for the same plans as the federal credit, which are plans "
        "enrolled in through the exchange. A tax unit that does not enroll "
        "has no premium to reduce. Take-up is effective_takes_up_aca, as in "
        "assigned_aca_ptc."
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("vt_premium_assistance", period) * tax_unit(
            "effective_takes_up_aca", period
        )
