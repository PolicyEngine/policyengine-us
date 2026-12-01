from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)


class medicaid_federal_share(Variable):
    value_type = float
    entity = Person
    label = "Medicaid federal share (FMAP applicable to enrollee)"
    documentation = (
        "Federal medical assistance percentage applied to this enrollee's "
        "Medicaid expenditures. Uses the ACA expansion FMAP (42 U.S.C. "
        "1396d(y), and 1396d(z)(2) for childless adults in pre-ACA expansion "
        "states) for adult-category enrollees with income at or below 133 "
        "percent of the poverty line plus the MAGI disregard (5 percentage "
        "points, or Indiana's 5 percent of the 133 percent standard through "
        "2020), in a state whose adult income limit reaches that level (CMS does "
        "not match a partial expansion at the enhanced rate). Adults in a "
        "state with a lower adult limit (such as Wisconsin's childless adults "
        "to 100 percent of the poverty line) and adults above that level in "
        "a state with a higher limit receive the state's regular FMAP (42 "
        "U.S.C. 1396d(b)), as do all other enrollment groups, including "
        "parents who are not newly eligible. In a state with a higher adult "
        "limit, 42 CFR 435.603(d)(4) gives the disregard to the optional "
        "adult group of 42 CFR 435.218, so the expansion FMAP stops at 133 "
        "percent of the poverty line there. Title XIX pays only "
        "for an enrollee in a Medicaid group who meets the federal "
        "immigration test. 42 U.S.C. 1396b(v)(1) bars payment for "
        "noncitizens who are neither permanent residents nor permanently "
        "residing under color of law. 8 U.S.C. 1611 and 1613 limit federal "
        "benefits to qualified noncitizens and bar most of them for five "
        "years after entry, with exemptions that include veterans, active "
        "duty members and their families. From October 1, 2026, 42 U.S.C. "
        "1396b(v)(5) limits payment to citizens, permanent residents, Cuban "
        "and Haitian entrants and Compact of Free Association migrants. The "
        "lawfully residing option for children and pregnant people (42 "
        "U.S.C. 1396b(v)(4)) is an exception to these limits. Every "
        "other enrollee reaches Medicaid only through state-funded coverage "
        "and gets no federal share. That coverage includes state coverage "
        "regardless of immigration status (California's state-funded "
        "Medi-Cal, former foster youth coverage included, and states that "
        "cover undocumented immigrants) and Illinois Health Benefits for "
        "Immigrants. It also includes Rhode Island's postpartum continuation "
        "outside the pregnancy group: RIte Start serves people not eligible "
        "under Title XIX or XXI, and CHIP and FCEP pregnancies are Title XXI "
        "coverage. An enrollee who also meets a federally matched group keeps "
        "that group's match. Title XIX matches emergency services for "
        "enrollees who fail the immigration test (42 U.S.C. 1396b(v)(2)), but "
        "per-enrollee cost is not split by service, so that match is not "
        "included. Separate Title XXI health services initiative funding is "
        "not included either."
    )
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396d",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapXIX-sec1396a.htm",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1611",
        "https://www.law.cornell.edu/uscode/text/8/1613",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=14007.8.&lawCode=WIC",
        "https://www.ilga.gov/Documents/legislation/ilcs/documents/030500050K12-4.35.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE42/42-12.3/42-12.3-3.htm",
        "https://www.medicaid.gov/medicaid/spa/downloads/RI-22-0024.pdf#page=7",
        "https://www.medicaid.gov/CHIP/Downloads/RI-22-0026.pdf#page=2",
    )
    defined_for = "medicaid_enrolled"

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.cost_share
        state = person.household("state_code", period)
        regular_fmap = p.fmap[state]
        category = person("medicaid_category", period)
        categories = category.possible_values
        # Title XIX pays for a noncitizen only within 42 U.S.C. 1396b(v)(1)
        # and (5) and 8 U.S.C. 1611 and 1613, apart from emergency services
        # under (v)(2) and the lawfully residing option under (v)(4).
        # is_federal_medicaid_immigration_status_eligible applies those
        # limits, (v)(4) included; is_medicaid_immigration_status_eligible
        # also counts state-funded coverage.
        federally_matched_route = (category != categories.NONE) & person(
            "is_federal_medicaid_immigration_status_eligible", period
        )
        no_federal_medicaid_match = ~federally_matched_route
        # The expansion FMAP covers only the subclause (VIII) adult group.
        # Adults above the group limit in a state with a higher one are
        # covered through an optional group at the regular FMAP. CMS also
        # requires a state to cover adults to the full group limit: adults in
        # a state with a lower limit are covered through a section 1115
        # demonstration at the regular FMAP. The group limit includes the
        # state's MAGI disregard (5 percentage points, or Indiana's 5 percent
        # of the standard through 2020). Where the state's adult limit exceeds
        # it, the state covers a higher optional adult group, and 42 CFR
        # 435.603(d)(4) applies the disregard to that group instead, so the
        # subclause (VIII) group stops at the federal income standard. A
        # lower expansion FMAP limit can further reduce that cutoff.
        adult_limit = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.adult.income_limit[state]
        group_limit = p.expansion_fmap_income_limit[state]
        state_qualifies = where(
            p.expansion_fmap_requires_full_adult_group,
            adult_limit >= group_limit,
            True,
        )
        higher_adult_group = adult_limit > group_limit
        person_limit = where(
            higher_adult_group,
            min_(
                group_limit - p.expansion_fmap_income_disregard,
                p.expansion_fmap_income_standard,
            ),
            group_limit,
        )
        within_adult_group_limit = medicaid_income_eligible(
            person, period, parameters, person_limit
        )
        expansion_adult = (
            (category == categories.ADULT) & state_qualifies & within_adult_group_limit
        )
        return select(
            [
                no_federal_medicaid_match,
                expansion_adult,
                category != categories.NONE,
            ],
            [0, p.expansion_fmap, regular_fmap],
            default=0,
        )
