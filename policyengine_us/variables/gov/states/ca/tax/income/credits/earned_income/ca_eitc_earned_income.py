from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_positive_income,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    tax_unit_parent_indices,
)

SELF_EMPLOYMENT_SOURCES = [
    "self_employment_income",
    "sstb_self_employment_income",
    "farm_operations_income",
    "partnership_self_employment_net_earnings",
]


def filers_disability_pay(tax_unit, period, parameters):
    """The filers' employer disability pay, without a dependent adult's.

    When no roles are entered, the model takes the oldest adult for the head
    and the next-oldest for the spouse, even if one is the other's dependent.
    """
    person = tax_unit.members
    pay = person("earned_disability_benefits", period)
    filer = on_federal_return(person, period)
    head = person("is_tax_unit_head", period)
    role = person("tax_unit_role_input", period)
    named = (role == role.possible_values.HEAD) | (role == role.possible_values.SPOUSE)
    for name in ["is_tax_unit_head", "is_tax_unit_spouse"]:
        named = named | (reported(person, name, period) & person(name, period))
    # An entered status says whether two adults file as a couple. Without one,
    # an entered unmarried partner does, and then their marital units.
    partner = person("is_unmarried_partner_of_household_head", period)
    marital_unit = person.marital_unit.reference_entity.members_entity_id
    couple = marital_unit == person.tax_unit.max(where(head, marital_unit, -1))
    # The head is part of a couple if somebody on the return shares that unit.
    couple = where(head, tax_unit.project(tax_unit.any(couple & ~head)), couple)
    couple = couple & ~tax_unit.project(tax_unit.any(partner))
    joint = tax_unit.filled_array(False)
    for name in ["filing_status", "ca_filing_status"]:
        entered = reported(tax_unit, name, period)
        if entered.any():
            status = tax_unit(name, period)
            joint = joint | (entered & (status == status.possible_values.JOINT))
            couple = where(tax_unit.project(entered), tax_unit.project(joint), couple)
    # Each of these entries is for a dependent of the filer. It counts if another
    # adult is there to file, or two others on a joint return. A parent's ID
    # doesn't say which of the two files.
    dependent = (
        ~person("is_related_to_head_or_spouse", period)
        | person("is_parent_of_filer_or_spouse", period)
        | person("is_grandparent_of_filer_or_spouse", period)
    )
    able = ~dependent & ~person("is_child", period)
    others = tax_unit.sum(able)
    shown = others > joint
    if period.start.year > 2025:
        # A dependent's pay stays in, as it did in 2026 before these entries were
        # read, if the model takes the filer for a dependent and so leaves out
        # the filer's own earnings.
        shown = shown & tax_unit.any(able & filer)
    dependent = dependent & tax_unit.project(shown)
    if period.start.year < 2026:
        # Of two adults who aren't a couple, either can be the filer. Only pay
        # below a dependent's gross income limit, 26 USC 152(d)(1)(B), can be
        # a dependent's. Through 2025 it counts for the head alone, and not for
        # a head who is entered as the partner or has less income than that
        # beside a filer who doesn't.
        limit = parameters(period).gov.irs.income.exemption.amount
        income = dependent_positive_income(person, period, parameters)
        files = tax_unit.any(filer & ~dependent & (income >= limit))
        below = tax_unit.project(files) & (income < limit)
        either_files = ~couple & tax_unit.project(others > 1)
        dependent = dependent | (
            either_files & (~head | partner | below) & (pay < limit)
        )
        # Nobody is married to their own parent. If an ID names one of the two whom
        # the model takes for a couple as the other's parent, they aren't one. The
        # one below the limit is then the dependent of the other.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        linked = tax_unit.filled_array(False)
        for parent in tax_unit_parent_indices(person, period):
            own_child = head_or_spouse & (parent >= 0) & head_or_spouse[parent]
            linked = linked | tax_unit.any(own_child)
        linked = couple & tax_unit.project(linked)
        dependent = dependent | (linked & below)
        couple = couple & ~linked
        # Once one family enters a role flag, Core reads false for each family
        # that leaves it blank. That can take a spouse off the return or put a
        # dependent on it. So such a family's pay stays out through 2025, unless
        # its filers are its head and spouse and its other adults are entered as
        # dependents.
        blank = tax_unit.filled_array(False)
        for name in ["is_tax_unit_head", "is_tax_unit_spouse", "is_tax_unit_dependent"]:
            entered = reported(person, name, period)
            blank = blank | (entered.any() & ~tax_unit.any(entered))
        # The loop ends with the dependent flag.
        entered_dependent = (role == role.possible_values.DEPENDENT) | (
            entered & person("is_tax_unit_dependent", period)
        )
        clear = where(
            filer,
            person("is_tax_unit_head_or_spouse", period),
            person("is_child", period) | entered_dependent,
        )
        # Somebody else's is_full_time_student entry sets a student's to false if
        # only their school or college is entered. The model can then take the
        # head's grown child for the spouse.
        student = (
            person("is_full_time_college_student", period)
            | person("is_in_k12_school", period)
            | person("is_in_secondary_school", period)
        )
        hidden = (
            student
            & ~person("is_full_time_student", period)
            & ~reported(person, "is_full_time_student", period)
        )
        age_limit = parameters(period).gov.irs.dependent.ineligible_age.student
        young = ~head & (person("age", period) < age_limit)
        guessed = person.marital_unit("is_couple_inferred_from_ages", period)
        grown_child = hidden & young & (guessed | ~couple)
        dependent = dependent | grown_child | ~head_or_spouse
        # Line 13 has the wages and the pay of the filer and the spouse alone. If
        # the model counts anybody else's too, all pay stays out through 2025.
        earns = (person("ca_taxable_wages", period) != 0) | (
            add(person, period, SELF_EMPLOYMENT_SOURCES) != 0
        )
        counted = filer & (earns | ((pay > 0) & (named | ~dependent)))
        sure = named | (couple & ~dependent)
        mixed = tax_unit.any(counted & ~sure) & (tax_unit.sum(counted) > 1)
        unclear = mixed | (blank & ~tax_unit.all(clear))
        filer = filer & ~tax_unit.project(unclear)
    return tax_unit.sum(pay * (filer & (named | ~dependent)))


class ca_eitc_earned_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "California earned income for the CalEITC, YCTC and FYTC"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=RTC&sectionNum=17052",  # (c)(4)
        "https://www.ftb.ca.gov/forms/2022/2022-3514-instructions.html",  # Line 13
        "https://www.ftb.ca.gov/forms/2023/2023-3514-booklet.html",  # Lines 13-19, Worksheet 3
        "https://www.ftb.ca.gov/forms/2024/2024-3514-booklet.html",  # Line 13
        "https://www.ftb.ca.gov/forms/2025/2025-3514-booklet.html",  # Line 13
        "https://www.ftb.ca.gov/forms/2026/2026-3514-booklet.html",  # Line 13
        "https://edd.ca.gov/siteassets/files/pdf_pub_ctr/de231eb.pdf#page=3",  # HSA payroll contributions
        "https://www.ftb.ca.gov/file/personal/income-types/in-home-support-services.html",
    )
    defined_for = StateCode.CA

    def formula_2022(tax_unit, period, parameters):
        disability_pay = filers_disability_pay(tax_unit, period, parameters)
        income = _net_income(tax_unit, period)
        total = income + disability_pay
        # Form 3514 is in whole dollars and its credit table starts at $1.
        # A total that rounds to less leaves disability pay out.
        return where(total >= 0.5, total, max_(0, income))

    def formula(tax_unit, period, parameters):
        return max_(0, _net_income(tax_unit, period))


def _net_income(tax_unit, period):
    # FTB 3514 line 13: filers' California taxable wages (W-2 box 16),
    # including all Medicaid waiver and IHSS payments.
    filer_wages = tax_unit_non_dep_sum("ca_taxable_wages", tax_unit, period)
    # FTB 3514 line 14: payments nontaxable for federal purposes that
    # the filer does not elect to include.
    excluded_waiver_payments = tax_unit_non_dep_sum(
        "ca_eitc_excluded_medicaid_waiver_payments", tax_unit, period
    )

    # FTB 3514 line 19 nets wages and business income or losses for the
    # whole return. Worksheet 3 includes farm income and partnership
    # self-employment earnings, less the deductible part of SE tax. A loss
    # of one spouse offsets the other spouse's wages before the final floor.
    self_employment_income = sum(
        tax_unit_non_dep_sum(source, tax_unit, period)
        for source in SELF_EMPLOYMENT_SOURCES
    )
    self_employment_tax_ald = tax_unit_non_dep_sum(
        "self_employment_tax_ald_person", tax_unit, period
    )
    return (
        filer_wages
        - excluded_waiver_payments
        + self_employment_income
        - self_employment_tax_ald
    )
