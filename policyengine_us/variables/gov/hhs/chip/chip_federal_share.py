from policyengine_us.model_api import *


class chip_federal_share(Variable):
    value_type = float
    entity = Person
    label = "CHIP federal share (enhanced FMAP)"
    documentation = (
        "Enhanced federal medical assistance percentage (eFMAP) applied to "
        "CHIP expenditures: regular state FMAP plus 30 percent of the gap "
        "between regular FMAP and 100 percent, capped at 85 percent "
        "(42 U.S.C. 1397ee(b)). Coverage in the child category is entirely "
        "state-funded when the child fails the federal CHIP immigration test."
    )
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXXI-sec1397ee.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title8/html/USCODE-2024-title8-chap14-subchapI-sec1611.htm",
        "https://www.nj.gov/humanservices/dmahs/documents/boards/maac/MAAC_Meeting_Presentation_1-15-26.pdf#page=28",
    )
    defined_for = "chip_enrolled"

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs
        fmap = p.medicaid.cost_share.fmap
        state = person.household("state_code", period)
        regular_fmap = fmap[state]
        efmap = min_(regular_fmap + 0.30 * (1 - regular_fmap), 0.85)
        # Apply 8 U.S.C. 1611 across state-funded child routes, including
        # New Jersey's Cover All Kids. FCEP covers the unborn child under
        # 42 CFR 457.10 regardless of the parent's immigration status.
        category = person("chip_category", period)
        state_funded_child = (category == category.possible_values.CHILD) & ~person(
            "is_federal_chip_immigration_status_eligible", period
        )
        return where(state_funded_child, 0, where(regular_fmap > 0, efmap, 0))
