from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip.income._budget import (
    grant_in_count,
    grant_without_children,
    half_sibling_is_open,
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
        # PDF pages 47, 58-60
        "https://hhs.iowa.gov/media/3968/download#page=47",
        "https://hhs.iowa.gov/media/3968/download#page=58",
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=32",
    )
    documentation = (
        "Enter in child_support_expense only ordered support actually paid for "
        "children living elsewhere, including arrears. Omit payments for children "
        "now home even when both parents are present. "
        "The first $50 a month of current child support is exempt, and past-due "
        "support has no exemption. One entry holds both. So the whole grant is "
        "worked out three times, each time with one count of support in all of the "
        "income tests: as entered, with all of it past due, and with all of it "
        "current. What a parent's unmarried companion gets may be for a child outside "
        "the grant, so the count with current support leaves that out. "
        "If the grant as entered lies between the two others or equals one "
        "of them, it stays. If not, the nearer one is paid. Where grants are equal, "
        "countable income decides in the same way which count is shown. "
        "The grant as entered leaves out a half-sibling whom only the parent ids let "
        "in. It always stays if such a half-sibling lives with a barred child, with "
        "two families, or with a further child whose only tie to the group is the "
        "half-sibling's parent. In other homes it stays if it is the highest and the "
        "family can choose who is in the group. That goes for a married couple with "
        "children of each and none together, for a minor parent with their own child in "
        "a grandparent's home, and for a family with a child on SSI. If only the last "
        "is so and the half-sibling has to be in the group with a related child, it "
        "stays only if it is nearer to the best grant that the family can choose."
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
        keeps, may_choose, together = half_sibling_is_open(spm_unit, period, parameters)
        # A married couple with children of each and none together, a minor parent who lives
        # with their own parent, and the family of a child on SSI can choose who applies
        # (rule 441-41.28(2)"b"(4) and (2), manual 4-C, pages 42 and 53 to 55). They get the
        # higher grant. If only a child on SSI gives the choice and the half-sibling has to
        # be in the group with a related child, the grant as entered is no such choice. It
        # stays only if it is nearer to the best of them.
        best = max_(current[0], grant_without_children(spm_unit, period, parameters))
        nearer = grant - best <= best - current[0]
        stays = (
            spm_unit("ia_fip_support_counts_as_entered", period)
            | between
            | keeps
            | (may_choose & ~below_current & (~together | nearer))
        )
        # The application settles the group. The as-entered approximation
        # would skip the companion tests and support paid elsewhere.
        separate = spm_unit.any(spm_unit.members("ia_fip_separate_applicant", period))
        stays = stays & ~separate
        c = IAFIPSupportCount
        return select(
            [stays, ~below_current], [c.AS_ENTERED, c.CURRENT], default=c.PAST_DUE
        )
