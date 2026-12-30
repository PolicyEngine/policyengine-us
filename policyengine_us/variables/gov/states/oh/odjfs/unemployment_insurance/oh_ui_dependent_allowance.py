from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_requalifying import read_at_claim_start


class oh_ui_dependent_allowance(Variable):
    """Incremental weekly benefit resulting from the dependency-class cap
    under ORC 4141.30(B) and (E), not a fixed per-dependent payment.
    """

    value_type = float
    entity = Person
    label = "Ohio UI weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = "oh_ui_monetarily_eligible"
    reference = "https://codes.ohio.gov/ohio-revised-code/section-4141.30"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.unemployment_insurance
        dependents = person("oh_ui_dependents_count", period)
        aww = person("oh_ui_average_weekly_wage", period)
        uncapped_wba = np.floor(aww * p.wba.replacement_rate)

        def allowance(tree):
            wba = tree.gov.states.oh.odjfs.unemployment_insurance.wba
            class_a_wba = min_(uncapped_wba, wba.max_amount_class_a)
            max_amount = where(
                dependents >= p.dependents.class_c_min_count,
                wba.max_amount_class_c,
                where(dependents > 0, wba.max_amount_class_b, wba.max_amount_class_a),
            )
            return max_(min_(uncapped_wba, max_amount) - class_a_wba, 0)

        return read_at_claim_start(person, period, parameters, "2024-12-29", allowance)
