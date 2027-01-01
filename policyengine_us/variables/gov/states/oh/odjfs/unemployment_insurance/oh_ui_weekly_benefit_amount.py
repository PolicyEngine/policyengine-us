from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_requalifying import read_at_claim_start


class oh_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Ohio UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "oh_ui_monetarily_eligible"
    reference = "https://codes.ohio.gov/ohio-revised-code/section-4141.30"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.unemployment_insurance.wba
        aww = person("oh_ui_average_weekly_wage", period)
        dependent_allowance = person("oh_ui_dependent_allowance", period)

        # ORC 4141.30(B)(3): half the average weekly wage, rounded down.
        # The minimum for an eligible claim follows from the wage test.
        def class_a(tree):
            wba = tree.gov.states.oh.odjfs.unemployment_insurance.wba
            return min_(np.floor(aww * p.replacement_rate), wba.max_amount_class_a)

        class_a_wba = read_at_claim_start(
            person, period, parameters, "2024-12-29", class_a
        )
        return class_a_wba + dependent_allowance
