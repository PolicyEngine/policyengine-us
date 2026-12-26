from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._child_support import (
    is_paid_child_support,
    whom_child_support_can_be_for,
)


class ms_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Mississippi TANF gross unearned income"
    documentation = (
        "Enter child support in child_support_received on the child it is for. It "
        "counts for a child in the case, and it doesn't count for a child on SSI. "
        "Support entered on a parent or another adult counts in full if everybody "
        "it can be for is in the case, also when that adult is left out, for "
        "example for SSI or immigration status. If it can be for somebody outside "
        "the case, ms_tanf_case_is_unsettled is true, and it counts like the "
        "adult's other income. If it is for a parent of 18 to 20 in the case, enter "
        "it in that parent's financial_assistance. If it is for a parent on SSI, "
        "leave it out, because it doesn't count."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=152",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=458",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=482",
    )

    def formula(person, period, parameters):
        # The model works out these grants from 2015 on. Before that, limits that the
        # newer formula reads have no value.
        share = person("ms_tanf_income_share", period)
        return person("tanf_gross_unearned_income", period) * share

    def formula_2015(person, period, parameters):
        share = person("ms_tanf_income_share", period)
        in_unit = person("ms_tanf_is_assistance_unit_member", period)
        is_entered_on_child, for_case, _ = whom_child_support_can_be_for(
            person, period, in_unit
        )
        # Support paid to a person who is left out belongs to the children in the
        # case (PDF page 482).
        paid_for_the_case = (
            is_paid_child_support(person, period)
            & ~in_unit
            & ~person.spm_unit("ms_tanf_case_is_unsettled", period)
            & ~is_entered_on_child
            & for_case
        )
        support = person("child_support_received", period)
        return person("tanf_gross_unearned_income", period) * share + where(
            paid_for_the_case, support * (1 - share), 0
        )
