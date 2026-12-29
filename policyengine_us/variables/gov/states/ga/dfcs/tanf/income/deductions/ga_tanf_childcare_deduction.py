from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    CENTS_PER_DOLLAR,
    truncate_monthly_amount,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
    reports_childcare_charge,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
)


class ga_tanf_childcare_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF childcare deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1615/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1610/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.income.deductions
        person = spm_unit.members
        dependent = person("is_tax_unit_dependent", period)
        # PAMMS 1615 also covers "the care of an incapacitated individual
        # in the home" at the $175 tier for individuals age two or above.
        adult = person("is_adult", period.this_year)
        year = period.this_year
        charges = person("pre_subsidy_childcare_expenses", year)
        # A child who files a return is claimed elsewhere, not a dependent on
        # that return. Count the child only with a charge of their own: a
        # family total doesn't show care for a teenager who files.
        # Infer a minor filer's children only on that return. Siblings
        # close in age can file together and still have separate bills.
        # A need for care entered on the filer, or a bill on one of her
        # children, shows that each bill stands on the person cared for.
        years = person("age", year)
        # Infer parenthood only for teenagers. This is a modeling assumption.
        filer = person("is_tax_unit_head", year) & ~adult & (years >= 13)
        filer_age = person.tax_unit.max(where(filer, years, -1))
        first = person("parent_1_id", year)
        second = person("parent_2_id", year)
        filer_first = person.tax_unit.sum(first * filer)
        filer_second = person.tax_unit.sum(second * filer)
        sibling = (
            (first != 0) & ((first == filer_first) | (first == filer_second))
        ) | ((second != 0) & ((second == filer_first) | (second == filer_second)))
        reported_charge = reports_childcare_charge(person, year)
        free_care = reported_charge & (charges == 0)
        filers_child = (
            dependent
            & ~adult
            & (filer_age - years >= PARENT_AGE_GAP)
            & ~sibling
            & ~free_care
        )
        filing_with_child = (
            filer
            & ~person("is_incapable_of_self_care", year)
            & person.tax_unit.any(filers_child)
            & ~person.tax_unit.any(filers_child & (charges > 0))
        )
        claimed_child = (
            person("claimed_as_dependent_on_another_return", year)
            & reported_charge
            & (charges > 0)
            & ~person("is_parent", year)
            & ~filing_with_child
        )
        minor = (dependent | claimed_child) & ~adult
        incapacitated_adult = adult & person(
            "is_incapable_of_self_care", period.this_year
        )
        age = person("age_in_month", period)
        # PAMMS 1615 lowers the limit the month after the second birthday.
        # A change in yearly age alone does not establish a January birthday.
        previous = period.offset(-1)
        reported = person("medicaid_ltss_monthly_age_explicit_marker", previous)
        limit_age = where(reported, person("age_in_month", previous), age)
        childcare_expenses = truncate_monthly_amount(
            spm_unit("childcare_expenses", period)
        )
        # PAMMS 1615: "$200 monthly for each child under the age of two"
        # and "$175 monthly for each individual age two or above"
        # PAMMS 1605: Childcare is an earned income deduction applied
        # in order after work expense
        # Apply each person's limit first. Only the unused part of a
        # child's limit remains available for the family child care bill.
        limit = p.childcare.calc(limit_age)
        own_bill = truncate_monthly_amount(person("care_expenses", period))
        own_care = min_(own_bill, limit) * (minor | incapacitated_adult)
        room = limit - own_care
        itemized = itemizes_childcare_charges(spm_unit, year)
        # Compare annual cents before dropping fractions of a monthly cent.
        bill = np.rint(
            spm_unit("childcare_expenses", year).astype(np.float64) * CENTS_PER_DOLLAR
        )
        charged = spm_unit.sum(np.rint(charges.astype(np.float64) * CENTS_PER_DOLLAR))
        # A subsidy leaves the adult share of a mixed bill unknown.
        adult_charge = spm_unit.any((charges > 0) & incapacitated_adult)
        unknown = spm_unit.any(
            (charges > 0) & ~(minor | incapacitated_adult | filing_with_child)
        )
        assigned = (
            itemized
            & (bill <= charged)
            & ~unknown
            & (~adult_charge | (bill == charged))
        )
        monthly = truncate_monthly_amount(
            person("pre_subsidy_childcare_expenses", period)
        )
        individual = min_(monthly, room) * (minor | incapacitated_adult)
        remaining = person.tax_unit.sum((room - individual) * filers_child)
        filer_bill = min_(monthly, remaining) * filing_with_child
        by_person = spm_unit.sum(individual + filer_bill)

        # Keep the pooled treatment of an explicit dependent adult charge
        # when the need for care is unknown. A family total alone gives
        # no evidence that any adult was charged for care.
        unresolved = dependent & adult & ~incapacitated_adult & (charges > 0)
        pooled = spm_unit.sum(room * minor) + itemized * spm_unit.sum(
            limit * unresolved
        )
        child_room = where(assigned, by_person, pooled)
        return min_(childcare_expenses, child_room) + spm_unit.sum(own_care)
