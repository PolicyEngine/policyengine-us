from policyengine_us.model_api import *


def enhanced_fmap(regular_fmap):
    """CHIP match under 42 U.S.C. 1397ee(b)(1), including CHIP-funded Medicaid."""
    efmap = min_(regular_fmap + 0.30 * (1 - regular_fmap), 0.85)
    return where(regular_fmap > 0, efmap, 0)


class chip_federal_share(Variable):
    value_type = float
    entity = Person
    label = "CHIP federal share (enhanced FMAP)"
    documentation = (
        "Enhanced federal medical assistance percentage (eFMAP) applied to "
        "CHIP expenditures: regular state FMAP plus 30 percent of the gap "
        "between regular FMAP and 100 percent, capped at 85 percent "
        "(42 U.S.C. 1397ee(b)(1)). A child in the CHIP child category who "
        "fails the federal CHIP immigration test is covered through a state "
        "route and gets no federal share (8 U.S.C. 1611)."
    )
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title42-section1397ee&num=0&edition=prelim",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title8/html/USCODE-2024-title8-chap14-subchapI-sec1611.htm",
    )
    defined_for = "chip_enrolled"

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs
        fmap = p.medicaid.cost_share.fmap
        state = person.household("state_code", period)
        regular_fmap = fmap[state]
        # 8 U.S.C. 1611 bars federal payment for a child with no federal
        # immigration route. A child in the CHIP child category who fails the
        # federal immigration test is there through a state route
        # (gov.hhs.chip.undocumented.child, or the age limit in
        # gov.hhs.medicaid.eligibility.regardless_of_immigration_status), and
        # the state alone funds that coverage, so the child gets no match. The
        # unborn-child route tests no immigration status and keeps its match.
        category = person("chip_category", period)
        federally_eligible = person(
            "is_federal_chip_immigration_status_eligible", period
        )
        state_funded_child = (
            category == category.possible_values.CHILD
        ) & ~federally_eligible
        return where(state_funded_child, 0, enhanced_fmap(regular_fmap))
