from policyengine_us.model_api import *


class or_erdc_filing_group_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Oregon ERDC child for filing group purposes"
    documentation = (
        "An unmarried child who meets the age test. Someone counts as married who "
        "shares a two-person marital unit, is entered or taken as the spouse on a "
        "return, or heads a return that has a spouse."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )

    def formula(person, period, parameters):
        # OAR 414-175-0015(2)(d)(B) puts an unmarried child in the caretaker's
        # group. This looks at each person's own marriage, because a family can
        # hold more than one couple.
        year = period.this_year
        couple = person.marital_unit.nb_persons() == 2
        spouse = person("is_tax_unit_spouse", year)
        joint_head = person("is_tax_unit_head", year) & person.tax_unit.any(spouse)
        married = couple | spouse | joint_head
        return person("or_erdc_under_child_age_limit", period) & ~married
