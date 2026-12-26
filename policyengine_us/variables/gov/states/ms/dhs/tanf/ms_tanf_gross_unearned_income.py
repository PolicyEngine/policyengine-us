from policyengine_us.model_api import *


class ms_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Mississippi TANF gross unearned income"
    documentation = (
        "Child support entered on a parent or another caretaker who is left out "
        "of the case for SSI or immigration status belongs to the child and "
        "counts in full. The model takes it as paid for a child in the case. "
        "Enter support for another child on that child."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=458",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=482",
    )

    def formula(person, period, parameters):
        share = person("ms_tanf_income_share", period)
        in_unit = person("ms_tanf_is_assistance_unit_member", period)
        child = person("ms_tanf_meets_child_age_limit", period)
        left_out = person("ms_tanf_receives_ssi", period) | ~person(
            "is_citizen_or_legal_immigrant", period.this_year
        )
        paid_for_child = (
            person("ms_tanf_is_family_member", period)
            & ~in_unit
            & ~child
            & left_out
            & person.spm_unit.any(in_unit & child)
        )
        rest_of_support = person("child_support_received", period) * (1 - share)
        return person("tanf_gross_unearned_income", period) * share + where(
            paid_for_child, rest_of_support, 0
        )
