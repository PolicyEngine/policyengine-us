from policyengine_us.model_api import *


class or_erdc_countable_earned_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Oregon ERDC countable earned income"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0035",
        "https://sharedsystems.dhsoha.state.or.us/DHSForms/Served/de2818.pdf#page=150",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].delc.erdc
        earned = add(person, period, p.income.countable_income.earned_sources)
        # OAR 414-175-0035(21)(a) excludes a child's earnings. A married person
        # isn't a child of the group, and the worker guide (page 150) counts the
        # income of a minor parent who applies as a caretaker. Where the entries
        # don't show who applies, the age test alone decides. A young parent's
        # earnings also count when she applies without an adult caretaker and
        # the entries show whose parent she is.
        caretaker = person("or_erdc_caretaker", period)
        unit = person.spm_unit
        child = where(
            unit("or_erdc_filing_group_unclear", period),
            person("or_erdc_under_child_age_limit", period),
            person("or_erdc_filing_group_child", period),
        )
        adult = caretaker & ~child
        young = unit("or_erdc_family_entered", period) & ~unit.any(adult)
        counted = where(young, caretaker, adult)
        return earned * counted
