from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_federal_share import enhanced_fmap

# Maine's December 2009 parent standard under ME-18-0007.
MAINE_2009_PARENT_LIMIT = 1.50


class medicaid_federal_share(Variable):
    value_type = float
    entity = Person
    label = "Federal share of Medicaid costs across enrolled months"
    documentation = (
        "Federal medical assistance percentage applied to this enrollee's "
        "Medicaid expenditures. Uses the ACA expansion FMAP for expansion "
        "adults (42 U.S.C. 1396d(y)) outside reported family Medicaid "
        "months. Maine parents covered under the December 2009 standard "
        "retain regular FMAP even in the adult group (1396d(y) and (z)). "
        "Uses regular FMAP for family months when available, the enhanced "
        "CHIP match for optional "
        "targeted children (42 U.S.C. 1397ee(b)(1)) and regular FMAP for all "
        "other enrollment groups (42 U.S.C. 1396d(b)). Title XIX pays only "
        "for an enrollee in a Medicaid group or with part-year family coverage who meets the federal "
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
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/me/me-18-0007.pdf",
        "https://www.ecfr.gov/current/title-42/section-433.206",
        "https://www.law.cornell.edu/uscode/text/42/1396d",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-119.pdf",
        "https://www.medicaid.gov/sites/default/files/2021-01/macpro-ig-transitional-medical-assistance.pdf#page=2",
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title42-section1397ee&num=0&edition=prelim",
        "https://www.law.cornell.edu/uscode/text/42/1396b#v",
        "https://www.law.cornell.edu/uscode/text/8/1611",
        "https://www.law.cornell.edu/uscode/text/8/1613",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=14007.8.&lawCode=WIC",
        "https://www.ilga.gov/Documents/legislation/ilcs/documents/030500050K12-4.35.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE42/42-12.3/42-12.3-3.htm",
        "https://www.medicaid.gov/medicaid/spa/downloads/RI-22-0024.pdf#page=7",
        "https://www.medicaid.gov/CHIP/Downloads/RI-22-0026.pdf#page=2",
    )
    defined_for = "medicaid_enrolled_for_any_month"

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.cost_share
        state = person.household("state_code", period)
        regular_fmap = p.fmap[state]
        category = person("medicaid_category", period)
        categories = category.possible_values
        part_year = person("medicaid_part_year_family_coverage", period)
        # Title XIX pays for a noncitizen only within 42 U.S.C. 1396b(v)(1)
        # and (5) and 8 U.S.C. 1611 and 1613, apart from emergency services
        # under (v)(2) and the lawfully residing option under (v)(4).
        # is_federal_medicaid_immigration_status_eligible applies those
        # limits, (v)(4) included; is_medicaid_immigration_status_eligible
        # also counts state-funded coverage.
        federally_matched_route = ((category != categories.NONE) | part_year) & person(
            "is_federal_medicaid_immigration_status_eligible", period
        )
        no_federal_medicaid_match = ~federally_matched_route
        # Mandatory family coverage precedes expansion (42 CFR 435.119(b)(4)).
        # Keep the expansion rate where the regular table is missing.
        family_share = where(
            regular_fmap > 0,
            person("medicaid_transitional_coverage_fraction", period),
            0,
        )
        nonfamily_fmap = p.expansion_fmap
        maine_adult = (state == StateCode.ME) & (category == categories.ADULT)
        if maine_adult.any():
            adult = parameters(period).gov.hhs.medicaid.eligibility.categories.adult
            # July 2, 2018 is first reflected in the January 2019 parameters.
            limits = getattr(adult, "income_limit", None)
            if getattr(limits, "ME", 0) > 0:
                # Today's lower parent income test would miss these parents.
                previously_covered = (
                    maine_adult
                    & person("is_parent_for_medicaid_nfc", period)
                    & (
                        person("medicaid_income_level", period)
                        <= MAINE_2009_PARENT_LIMIT
                    )
                )
                nonfamily_fmap = where(previously_covered, regular_fmap, nonfamily_fmap)
        adult_fmap = regular_fmap * family_share + nonfamily_fmap * (1 - family_share)
        match = select(
            [
                no_federal_medicaid_match,
                (category == categories.ADULT) & ~part_year,
                category == categories.OPTIONAL_TARGETED_CHILD,
            ],
            [0, adult_fmap, enhanced_fmap(regular_fmap)],
            default=regular_fmap,
        )

        # Apply midyear changes under section 1903(v)(5) by service
        # month. State-funded continuation need not end on the same date.
        months = period.get_subperiods(MONTH)

        def statuses(month):
            return parameters(
                month
            ).gov.hhs.medicaid.eligibility.eligible_immigration_statuses

        if np.array_equal(statuses(months[0]), statuses(months[-1])):
            return match
        eligible = 0
        covered = 0
        expenditures = 0
        matched = 0
        for month in months:
            allowed = person(
                "is_federal_medicaid_immigration_status_eligible_monthly", month
            )
            active = person("medicaid_expenditure_month", month)
            covered = covered + active.astype(int)
            eligible = eligible + (allowed & active).astype(int)
            # A claim in one month is not recurring monthly income.
            if has_input_for_period(
                person.simulation, "medicaid_monthly_expenditure", month
            ):
                amount = max_(person("medicaid_monthly_expenditure", month), 0)
                expenditures = expenditures + amount
                matched = matched + amount * allowed
        # Coverage dates locate spending when claims have no dollar detail.
        # Explicit claims remain authoritative, including late adjustments.
        months_share = np.divide(
            eligible, covered, out=np.zeros(person.count), where=covered > 0
        )
        if np.isscalar(expenditures):
            return match * months_share
        fraction = np.divide(
            matched,
            expenditures,
            out=months_share,
            where=expenditures > 0,
        )
        return match * fraction
