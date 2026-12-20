from policyengine_us.model_api import *

# Arkansas-exempt income sources omitted from ar_agi_joint that count toward
# "total income from all sources" for Low Income Tax Table eligibility under
# A.C.A. § 26-51-301(g) and AR1000F Low Income Tax Tables Qualification 1.
# (Note: interest_income already includes tax_exempt_interest_income in
# ar_gross_income_joint; us_govt_interest_person is subtracted in ar_exemptions.)
_AR_LOW_INCOME_EXEMPT_SOURCES = (
    "social_security",
    "us_govt_interest_person",
    "tax_exempt_disability_benefits",
    "workers_compensation",
    "veterans_benefits",
)


def _eval_low_income_table(income_attributed_to_head, filing_status, dependents, p):
    status = filing_status.possible_values
    return select(
        [
            filing_status == status.SINGLE,
            (filing_status == status.HEAD_OF_HOUSEHOLD) & (dependents <= 1),
            (filing_status == status.HEAD_OF_HOUSEHOLD) & (dependents > 1),
            filing_status == status.SEPARATE,
            (filing_status == status.SURVIVING_SPOUSE) & (dependents <= 1),
            (filing_status == status.SURVIVING_SPOUSE) & (dependents > 1),
            (filing_status == status.JOINT) & (dependents <= 1),
            (filing_status == status.JOINT) & (dependents > 1),
        ],
        [
            p.single.calc(income_attributed_to_head, right=True),
            p.head_of_household.no_or_one_dependent.calc(
                income_attributed_to_head, right=True
            ),
            p.head_of_household.two_or_more_dependents.calc(
                income_attributed_to_head, right=True
            ),
            # Separate filers are ineligible to use the low income tax tables
            np.inf,
            p.surviving_spouse.no_or_one_dependent.calc(
                income_attributed_to_head, right=True
            ),
            p.surviving_spouse.two_or_more_dependents.calc(
                income_attributed_to_head, right=True
            ),
            p.joint.no_or_one_dependent.calc(income_attributed_to_head, right=True),
            p.joint.two_or_more_dependents.calc(income_attributed_to_head, right=True),
        ],
        default=0,
    )


class ar_low_income_tax_joint(Variable):
    value_type = float
    entity = Person
    label = "Arkansas low income tax when married couples are filing separately"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2022_AR1000F_and_AR1000NR_Instructions.pdf#page=29",
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2021R/Public/ACT483.pdf#page=3",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
        "https://www.dfa.arkansas.gov/wp-content/uploads/TaxTables_FI_2025.pdf#page=3",
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-301/",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=14",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=28",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        # A spouse's loss can make the joint total negative; the tax base
        # cannot be.
        agi = max_(add(person.tax_unit, period, ["ar_agi_joint"]), 0)
        head = person("is_tax_unit_head", period)
        agi_attributed_to_head = agi * head
        p = parameters(period).gov.states.ar.tax.income.rates.low_income_tax_tables
        filing_status_separate = person.tax_unit("filing_status", period)
        # Arkansas leaves the table's dependent count undefined in 26-51-301.
        # We use the form's line 7B count to fill that gap: IRC 152 dependents
        # under 26-51-501(a)(3)(B), not unrestricted household members.
        # IRC 152(b)(1) leaves none when either filer can be claimed.
        # The would-be claimant's filing exception (not required to file and
        # filing only for a refund, Publication 501) restores the dependents.
        filer_is_dependent = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        dependents = where(
            filer_is_dependent, 0, person.tax_unit("tax_unit_dependents", period)
        )
        # A.C.A. § 26-51-301(h) and AR1000F Line 26: a taxpayer claiming a
        # retirement or disability benefits exemption under § 26-51-307 is not
        # eligible to use the Low Income Tax Tables.
        claims_retirement_exemption = person.tax_unit.any(
            person(
                "ar_capped_retirement_or_disability_benefits_exemption_person",
                period,
            )
            > 0
        )
        # A.C.A. § 26-51-301(g) and 2025 AR1000F Instructions p. 28: eligibility
        # depends on total income from all sources regardless of whether taxable
        # to Arkansas (including exempt Social Security and other exempt income).
        on_return = person("is_tax_unit_head_or_spouse", period) & ~person(
            "is_tax_unit_dependent", period
        )
        exempt_income = person.tax_unit.sum(
            max_(add(person, period, list(_AR_LOW_INCOME_EXEMPT_SOURCES)), 0)
            * on_return
        )
        all_source_income_attributed_to_head = (agi + exempt_income) * head
        all_source_check = _eval_low_income_table(
            all_source_income_attributed_to_head,
            filing_status_separate,
            dependents,
            p,
        )
        exceeds_all_source_limit = person.tax_unit.any(np.isinf(all_source_check))

        low_income_tax = _eval_low_income_table(
            agi_attributed_to_head, filing_status_separate, dependents, p
        )
        return where(
            claims_retirement_exemption | exceeds_all_source_limit,
            np.inf,
            low_income_tax,
        )
