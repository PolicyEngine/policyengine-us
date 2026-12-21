from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.adjusted_earnings import (
    earnings_before_zero_floor,
)


def ar_earned_before_zero_floor(person, period, parameters, taxable_wages):
    """IRC §32(c)(2) / §1402(a) earned income before the zero floor.

    Includes Schedule F farm operations and active general-partner
    self-employment earnings alongside Schedule C net profit and wages so
    farm and active partnership income are not omitted from dependent-care
    and childcare earned-income limits.
    """
    return (
        earnings_before_zero_floor(person, period, parameters, taxable_wages)
        + person("farm_operations_income", period)
        + person("partnership_self_employment_net_earnings", period)
    )


def ar_lesser_head_spouse_earned(
    tax_unit, period, parameters, head_earnings, spouse_earnings
):
    """Arkansas earned-income limit for IRC §129(b) and §21(d)/AR2441.

    A two-spouse Arkansas tax unit files Status 2 (joint) or Status 4
    (combined separate on same return) even when federal filing_status is
    SEPARATE, so both spouses' earnings apply unless treated as unmarried.
    """
    p = parameters("2020-01-01").gov.irs.credits.cdcc
    filing_status = tax_unit("filing_status", period)
    statuses = filing_status.possible_values
    person = tax_unit.members
    is_head = person("is_tax_unit_head", period)
    is_spouse = person("is_tax_unit_spouse", period)
    has_spouse = tax_unit.any(is_spouse)
    treated_as_unmarried = tax_unit("cdcc_treated_as_unmarried", period)
    ar_two_spouse = (
        (filing_status == statuses.JOINT)
        | (has_spouse & (filing_status == statuses.SEPARATE))
    ) & ~treated_as_unmarried

    floor_eligible = person("cdcc_income_floor_eligible", period)
    head_floor_eligible = tax_unit.sum(is_head * floor_eligible) > 0
    spouse_floor_eligible = tax_unit.sum(is_spouse * floor_eligible) > 0
    qualifying_individuals = tax_unit("count_cdcc_eligible", period)
    floor = p.deemed_earned_income.calc(qualifying_individuals)

    no_deem = min_(head_earnings, spouse_earnings)
    deem_head = where(
        head_floor_eligible,
        min_(max_(head_earnings, floor), spouse_earnings),
        0,
    )
    deem_spouse = where(
        spouse_floor_eligible,
        min_(max_(spouse_earnings, floor), head_earnings),
        0,
    )
    joint_earnings = max_(no_deem, max_(deem_head, deem_spouse))
    return where(ar_two_spouse, joint_earnings, head_earnings)


class ar_taxable_dependent_care_benefits(Variable):
    value_type = float
    entity = Person
    label = "Arkansas taxable dependent care benefits"
    documentation = (
        "Employer-provided dependent care benefits included in Arkansas gross "
        "income above the A.C.A. § 26-51-404(b)(12)(A) exclusion, which adopts "
        "IRC § 129 as in effect on January 1, 2005 ($5,000 cap; $2,500 married "
        "filing separately) rather than federal 2021 ARPA or 2026+ increases."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-4/section-26-51-404/",
        "https://www.govinfo.gov/content/pkg/USCODE-2005-title26/pdf/USCODE-2005-title26-chap1-subchapB-partIII.pdf#page=70",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        # Restrict employer-provided dependent-care benefits to the filers
        # (head and spouse); a dependent's own employer benefits belong on
        # the dependent's separate return.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        benefits = where(
            head_or_spouse,
            person("dependent_care_employer_benefits", period),
            0,
        )
        unit_benefits = tax_unit.sum(benefits)
        if not np.any(unit_benefits > 0):
            if has_input_for_period(
                person.simulation, "taxable_dependent_care_benefits", period
            ):
                return where(
                    head_or_spouse,
                    person("taxable_dependent_care_benefits", period),
                    0,
                )
            return np.zeros(person.count, dtype=float)
        p_cap = parameters(
            period
        ).gov.states.ar.tax.income.gross_income.dependent_care_exclusion_cap
        filing_status = tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        has_spouse = tax_unit.any(person("is_tax_unit_spouse", period))
        treated_as_unmarried = tax_unit("cdcc_treated_as_unmarried", period)
        # On a two-spouse Arkansas tax unit, federal SEPARATE still represents
        # both spouses' combined cap ($5,000 joint / $2,500 per spouse) rather
        # than a single $2,500 cap for the entire couple.
        eff_status = statuses.encode(
            where(
                has_spouse & (filing_status == statuses.SEPARATE),
                statuses.JOINT,
                filing_status.decode(),
            )
        )
        dollar_cap = where(
            treated_as_unmarried,
            p_cap["SINGLE"],
            p_cap[eff_status],
        )
        sim = person.simulation
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        excluded_mw = person("excluded_medicaid_waiver_payments", period)
        on_line_1z = person(
            "elects_medicaid_waiver_payments_in_earned_income", period
        ) | person("elects_medicaid_waiver_payments_in_actc_earned_income", period)
        waived_mil_pay = where(
            person("ar_claims_military_service_income_exemption", period),
            0,
            max_(person("military_service_income", period), 0),
        )
        fed_taxable_wages = (
            person("irs_employment_income", period) - excluded_mw * ~on_line_1z
        )
        ar_taxable_wages = fed_taxable_wages + waived_mil_pay
        fed_base_earned = max_(
            0,
            earnings_before_zero_floor(person, period, parameters, fed_taxable_wages),
        )
        ar_raw_earned = ar_earned_before_zero_floor(
            person, period, parameters, ar_taxable_wages
        )
        ar_base_earned = max_(0, ar_raw_earned)
        adj_supplied = has_input_for_period(sim, "adjusted_earnings", period)
        if has_input_for_period(sim, "head_earned", period) or adj_supplied:
            fed_head = tax_unit.sum(is_head * fed_base_earned)
            ar_head_raw = tax_unit.sum(is_head * ar_raw_earned)
            head_earned = max_(
                0, ar_head_raw + (tax_unit("head_earned", period) - fed_head)
            )
        else:
            head_earned = tax_unit.sum(is_head * ar_base_earned)
        if has_input_for_period(sim, "spouse_earned", period) or adj_supplied:
            fed_spouse = tax_unit.sum(is_spouse * fed_base_earned)
            ar_spouse_raw = tax_unit.sum(is_spouse * ar_raw_earned)
            spouse_earned = max_(
                0, ar_spouse_raw + (tax_unit("spouse_earned", period) - fed_spouse)
            )
        else:
            spouse_earned = tax_unit.sum(is_spouse * ar_base_earned)
        earned_income_limit = ar_lesser_head_spouse_earned(
            tax_unit,
            period,
            parameters,
            head_earned,
            spouse_earned,
        )
        qualified_expenses = where(
            tax_unit("count_cdcc_eligible", period) > 0,
            tax_unit("dependent_care_assistance_qualified_expenses", period),
            0,
        )
        ar_exclusion = max_(
            min_(
                unit_benefits,
                min_(qualified_expenses, min_(dollar_cap, earned_income_limit)),
            ),
            0,
        )
        unit_taxable = max_(unit_benefits - ar_exclusion, 0)
        share = np.divide(
            benefits,
            unit_benefits,
            out=np.zeros_like(benefits),
            where=unit_benefits > 0,
        )
        computed = unit_taxable * share
        if has_input_for_period(
            person.simulation, "taxable_dependent_care_benefits", period
        ):
            return where(
                unit_benefits > 0,
                computed,
                where(
                    head_or_spouse,
                    person("taxable_dependent_care_benefits", period),
                    0,
                ),
            )
        return computed
