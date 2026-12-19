from policyengine_us.model_api import *


class ga_power_iqd(Variable):
    value_type = float
    entity = Household
    definition_period = MONTH
    label = "Georgia Power Income-Qualified Discount"
    unit = USD
    reference = (
        "https://www.georgiapower.com/content/dam/georgia-power/pdfs/tariffs/iqd.pdf",
        "https://www.georgiapower.com/residential/assistance/income-qualified-discount.html",
    )
    defined_for = "ga_power_iqd_eligible"

    def formula(household, period, parameters):
        p = parameters(period).gov.states.ga.psc.iqd.discount
        # The credit cannot make the bill negative, and unused credit does not
        # carry over. Georgia Power limits the discount to the metered electric
        # service and fuel cost recovery parts of the bill, before sales tax.
        # The model has one electricity expense, so it caps the combined
        # discount at the whole bill. A bill that nets to a credit gets none.
        electricity_expense = max_(
            0, add(household, period, ["pre_subsidy_electricity_expense"])
        )
        return min_(p.non_fuel + p.fuel, electricity_expense)
