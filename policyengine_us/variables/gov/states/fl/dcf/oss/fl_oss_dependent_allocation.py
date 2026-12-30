from policyengine_us.model_api import *


class fl_oss_dependent_allocation(Variable):
    value_type = float
    entity = Person
    label = "Florida OSS income allocated to community dependents"
    unit = USD
    definition_period = MONTH
    defined_for = "fl_oss_eligible"
    reference = (
        "https://web.archive.org/web/20151223225959id_/http://www.dcf.state.fl.us/programs/access/docs/esspolicymanual/2600.pdf#page=57",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=57",
    )
    documentation = """
    Income the resident must set aside for qualifying dependents in the
    community. DCF tests eligibility before allocating this amount.
    """

    def formula_2017_01_01(person, period, parameters):
        p = parameters(period).gov.states.fl.dcf.oss
        allowance = p.dependent_allowance
        spouse = person("fl_oss_has_dependent_spouse", period)
        children = max_(person("fl_oss_dependent_children", period), 0)
        dependent_income = max_(person("fl_oss_dependent_countable_income", period), 0)
        need = max_(
            spouse * allowance.spouse + children * allowance.child - dependent_income, 0
        )
        income = person("fl_oss_countable_income", period)
        available = max_(income - p.pna, 0)
        # Section 2640.0131.05 applies to the individual budget.
        couple = person("fl_oss_couple_rate_applies", period)
        return where(couple, 0, min_(available, need))
