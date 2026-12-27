from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip.income._budget import (
    grant_in_count,
    has_related_child,
)


class IAFIPSupportCount(Enum):
    AS_ENTERED = "Income of the person it is entered on"
    PAST_DUE = "Income of the children in the group, all of it past due"
    CURRENT = "Income of the children in the group, all of it current"


class ia_fip_support_count(Variable):
    value_type = Enum
    entity = SPMUnit
    possible_values = IAFIPSupportCount
    default_value = IAFIPSupportCount.PAST_DUE
    label = "Iowa FIP count of child support that the whole grant uses"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        # PDF pages 43, 88
        "https://hhs.iowa.gov/media/3970/download#page=43",
        "https://hhs.iowa.gov/media/3970/download#page=88",
    )
    documentation = (
        "The first $50 a month of current child support is exempt, and past-due "
        "support has no exemption. One entry holds both. So the whole grant is "
        "worked out three times, each time with one count of support in all of the "
        "income tests: as entered, with all of it past due, and with all of it "
        "current. What a parent's unmarried companion gets may be for a child outside "
        "the grant, so the count with current support leaves that out. "
        "If the grant as entered lies between the two others or equals one "
        "of them, it stays. If not, the nearer one is paid. Where grants are equal, "
        "countable income decides in the same way which count is shown."
    )

    def formula_2010_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip
        # Without the children whom only a role or parent ids let in, some homes
        # have no eligible child. There all of the support counts.
        has_child = has_related_child(spm_unit, period)

        home, exemption = [spm_unit, period, p], p.income.child_support_exemption
        grant, countable = grant_in_count(*home, True)
        entered = where(has_child, grant, -1), countable
        past_due = grant_in_count(*home, False)
        current = grant_in_count(*home, False, exemption)

        def gives_more(count, other):
            """A higher grant, or an equal one with less countable income."""
            equal = (count[0] == other[0]) & (count[1] < other[1])
            return (count[0] > other[0]) | equal

        below_current = gives_more(current, entered)
        between = gives_more(entered, past_due) & below_current
        stays = spm_unit("ia_fip_support_counts_as_entered", period) | between
        c = IAFIPSupportCount
        return select(
            [stays, ~below_current], [c.AS_ENTERED, c.CURRENT], default=c.PAST_DUE
        )
