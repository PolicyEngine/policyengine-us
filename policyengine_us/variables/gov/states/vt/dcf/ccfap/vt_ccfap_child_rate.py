from policyengine_us.model_api import *


class vt_ccfap_child_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = "vt_ccfap_eligible_child"
    label = "Vermont CCFAP monthly rate for the child before the family share"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Understanding-Payments.pdf#page=1",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=13",
    )

    def formula(person, period, parameters):
        # From 2023-12-17 payment is based on the state rate regardless of the
        # provider's charges. Before then, Vermont paid the lesser of the state
        # rate and the provider's rate, and the child's bill stands in for that.
        # An omitted charge leaves the rate uncapped. A reported zero charge
        # caps it at zero under the earlier rule. The model reads parameters at the
        # start of each month, so all of December 2023 falls under that rule.
        # Source: CCFAP Understanding Payments (Q3 and "Jane Smith" example)
        # https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Understanding-Payments.pdf
        p = parameters(period).gov.states.vt.dcf.ccfap.rates
        in_care = person("vt_ccfap_in_care", period)
        weekly_rate = person("vt_ccfap_state_rate", period)
        if not p.pays_above_provider_charge:
            year = period.this_year
            simulation = person.simulation
            bill_reported = has_input_for_period(
                simulation, "pre_subsidy_childcare_expenses", year
            ) or has_input_for_period(
                simulation, "spm_unit_pre_subsidy_childcare_expenses", year
            )
            has_charges = person.spm_unit.any(
                person("pre_subsidy_childcare_expenses", year) != 0
            )
            monthly_bill = person("vt_ccfap_child_bill", period)
            weekly_bill = max_(monthly_bill, 0) * MONTHS_IN_YEAR / WEEKS_IN_YEAR
            weekly_rate = where(
                bill_reported | has_charges, min_(weekly_rate, weekly_bill), weekly_rate
            )
        return weekly_rate * in_care * WEEKS_IN_YEAR / MONTHS_IN_YEAR
