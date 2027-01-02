from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_positive_income,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def entered(person, name, period):
    """This person's own entry. Another household's entry only stores zero here."""
    return reported(person, name, period) | (
        has_input_for_period(person.simulation, name, period)
        & (person(name, period) > 0)
    )


def pension_entered(person, period):
    return entered(person, "taxable_private_pension_income", period) | entered(
        person, "taxable_public_pension_income", period
    )


def total_pension(person, period):
    # Only the two inputs that stand for employee pensions count. Military
    # retirement pay has an input of its own. A nontaxable amount can be a
    # rollover, which Form 8880 leaves out.
    return max_(person("taxable_private_pension_income", period), 0) + max_(
        person("taxable_public_pension_income", period), 0
    )


def own_pension(person, period, parameters):
    """This person's pension without the annuity from outside a qualified plan."""
    pension = total_pension(person, period)
    name = "savers_credit_other_annuity_income"
    if not any_entered(person.simulation, [name]):
        return pension
    # Follow each person's own entries. In a year without an entry, the annuity
    # keeps its share of the pension that is carried forward. Beside a pension
    # entered for the year, it grows like other dollar inputs.
    annuity = np.zeros(person.count)
    share = np.zeros(person.count)
    last_index = 1
    for offset in range(2015 - period.start.year, 1):
        year = period.offset(offset, "year")
        index = parameters(
            year
        ).calibration.gov.cbo.income_by_source.adjusted_gross_income_per_capita
        stated = entered(person, name, year)
        annuity = where(
            stated, max_(person(name, year), 0), annuity * index / last_index
        )
        last_index = index
        total = total_pension(person, year)
        share = where(
            stated | pension_entered(person, year),
            min_(annuity / (total + (total == 0)), 1),
            share,
        )
    return pension * (1 - share)


def shown_as_couple(person, period, paired):
    """Whether an entry shows that the two joint filers are spouses.

    Without one, the model works out a joint return for any two adults of a
    tax unit, and the second can be a dependent."""
    unit = person.tax_unit.reference_entity
    spouse = reported(person, "is_tax_unit_spouse", period) & person(
        "is_tax_unit_spouse", period
    )
    explicit = (
        unit("tax_unit_roles_supplied", period)
        | unit.any(spouse)
        | (reported(unit, "filing_status", period) & unit("tax_unit_is_joint", period))
    )
    marriage = person.marital_unit
    ids = unit.members_entity_id
    married = (marriage.sum(paired) == 2) & (marriage.min(ids) == marriage.max(ids))
    return unit.project(explicit) | married


def paired_by_age(person):
    """Whether the model made this couple from two ages, without an entry."""
    name = "is_couple_inferred_from_ages"
    simulation = person.simulation
    years = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    return np.any([person.marital_unit(name, year) for year in years], axis=0)


def beside_dependent(person, period, parameters):
    """Whether the other joint filer is a dependent with a pension this year.

    Two marital units in one household are two unmarried people, unless an
    entry names a joint return. An adult whose gross income is below the limit
    in 26 USC 152(d)(1)(B) can be the saver's dependent. The income here leaves
    Social Security out, which 26 USC 86 doesn't tax for a single person with
    so little other income."""
    paired = person("is_tax_unit_head_or_spouse", period) & person.tax_unit(
        "tax_unit_is_joint", period
    )
    limit = parameters(period).gov.irs.income.exemption.amount
    dependent = (
        paired
        & (own_pension(person, period, parameters) > 0)
        & (dependent_positive_income(person, period, parameters) < limit)
    )
    other = person.tax_unit.any(dependent) & ~dependent
    home = person.household.reference_entity.members_entity_id
    together = person.tax_unit.sum(where(paired, home, 0)) == 2 * home
    return paired & other & together & ~shown_as_couple(person, period, paired)


def pension_for_filer(person, year, period, paired, parameters):
    """Employer pension of an earlier year, with the spouse's share."""
    # A year without an entry holds a pension carried over from before. It
    # counts only if the pension still runs in the credit year.
    known = pension_entered(person, year) | (total_pension(person, period) > 0)
    own = where(known, own_pension(person, year, parameters), 0)
    couple = shown_as_couple(person, year, paired & ~paired_by_age(person))
    return where(paired & couple, person.tax_unit.sum(where(paired, own, 0)), own)


class savers_credit_employer_pension_distributions(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Employer pensions that reduce the saver's credit contributions"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/25B#d_2",
        "https://www.irs.gov/pub/irs-pdf/f8880.pdf#page=2",
    )

    def formula(person, period, parameters):
        own = own_pension(person, period, parameters)
        # Section 25B(d)(2)(D) includes both spouses in each joint column.
        filer = person("is_tax_unit_head_or_spouse", period)
        joint = person.tax_unit("tax_unit_is_joint", period)
        both = person.tax_unit.sum(where(filer, own, 0))
        shared = joint & filer & ~beside_dependent(person, period, parameters)
        return where(shared, both, own)
