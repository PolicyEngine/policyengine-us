from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility._pregnancy import (
    outside_unborn_unit,
    qualifying_pregnancy,
)
from policyengine_us.variables.gov.states.ne.dhhs.adc.income.ne_adc_gross_earned_income import (
    nonparent_grandparent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class ne_adc_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nebraska ADC countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1726",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1713",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223",
        # 468 NAC 2-007.02B1
        "https://dhhs.ne.gov/Documents/Title-468-Complete.pdf#page=33",
        "https://dhhs.ne.gov/Documents/468-000-337.pdf#page=1",
    )
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        earned = spm_unit("ne_adc_countable_earned_income", period)
        return earned + _unit_unearned_income(spm_unit, period, parameters)


def _unit_unearned_income(spm_unit, period, parameters):
    person = spm_unit.members
    income = person("tanf_gross_unearned_income", period)
    # 468 NAC 2-007.01 and 2-007.10, first full month after August 29, 2022.
    if period.start >= (2022, 9, 1):
        year = period.this_year
        receives_ssi = person("ssi", period) > 0
        parent = person("is_parent", year)
        # 468 NAC 2-007.02 includes a specified relative's spouse's
        # income. TANF gross unearned income already omits SSI itself.
        grandparent = (
            person("ne_adc_unit_member", period)
            & person("is_grandparent_raising_grandchild", year)
            & ~parent
        )
        spouse = person.marital_unit.any(grandparent) & ~person.spm_unit.any(
            parent & ~person("is_child", year)
        )
        # 468 NAC 2-009.06 attributes an undocumented parent's income.
        excluded_relative = (
            ~person("is_citizen_or_legal_immigrant", year)
            & ~receives_ssi
            & nonparent_grandparent(person, period)
        )
        income = where((receives_ssi & ~spouse) | excluded_relative, 0, income)
    if period.start < (2015, 1, 1):
        return spm_unit.sum(income)
    outside = outside_unborn_unit(person, period, parameters)
    unit_income = spm_unit.sum(where(outside, 0, income))
    # The 2022 chapter has its own rule, 468 NAC 2-007.07, not modeled here.
    if period.start >= (2022, 9, 1):
        return unit_income
    return unit_income + _deemed_from_parents(spm_unit, outside, period, parameters)


def _deemed_from_parents(spm_unit, outside, period, parameters):
    """Income the parents of an unmarried pregnant minor are deemed to give."""
    # 468 NAC 2-007.02B1 and 468-000-337. A minor who has married counts as
    # emancipated under 468 NAC 2-007.02D.
    person = spm_unit.members
    p = parameters(period).gov.states.ne.dhhs.adc.income.minor_parent
    young = np.floor(person("age_in_month", period)) <= p.age_limit
    minor = (
        young
        & person("ne_adc_unit_member", period)
        & (person.marital_unit.nb_persons() == 1)
        & qualifying_pregnancy(person, period, parameters)
    )
    first, second = co_resident_parent_indices(person, period)
    has_first = (first >= 0) & outside[first]
    has_second = (second >= 0) & outside[second]
    gross = person("tanf_gross_earned_income", period) + person(
        "tanf_gross_unearned_income", period
    )
    income = where(has_first, gross[first], 0) + where(has_second, gross[second], 0)
    # The family is the parents and their other children of 18 or younger.
    # It leaves out the minor and the unborn child.
    children = linked_child_count(person, period, young)
    siblings = (
        max_(
            where(has_first, children[first], 0),
            where(has_second, children[second], 0),
        )
        - 1
    )
    size = has_first.astype(int) + has_second + siblings
    state_group = person.household("state_group_str", period.this_year)
    guideline = fpg(size, state_group, period, parameters) / MONTHS_IN_YEAR
    excess = max_(income - p.fpg_rate * guideline, 0)
    # Two pregnant sisters in one unit share the same parents' income.
    return spm_unit.max(where(minor & (has_first | has_second), excess, 0))
