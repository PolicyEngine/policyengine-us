from policyengine_us.model_api import *


class or_erdc_countable_earned_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Oregon ERDC countable earned income"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0035"
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].delc.erdc
        earned = add(person, period, p.income.countable_income.earned_sources)
        # OAR 414-175-0035(21)(a) excludes a child's earnings. A young parent's
        # earnings count when she applies without an adult caretaker.
        caretaker = person("or_erdc_caretaker", period)
        adult = caretaker & ~person("or_erdc_filing_group_child", period)
        counted = where(person.spm_unit.any(adult), adult, caretaker)
        return earned * counted
