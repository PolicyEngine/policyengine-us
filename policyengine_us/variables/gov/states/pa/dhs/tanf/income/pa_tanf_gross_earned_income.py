from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.pa.dhs.tanf.income.pa_tanf_gross_unearned_income import (
    total_or_parts,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    linked_child_count,
)


class pa_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania TANF gross earned income"
    documentation = (
        "Farm profit counts as earnings, with losses treated as zero, when a "
        "child's parent ID, an own-child count or a tax return identifies the "
        "farmer as a parent of a child at home or that parent's spouse. "
        "Without a child, farm profit counts only if nobody else lives with "
        "the farmer and any spouse."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter183/chap183toc.html"

    def formula(person, period, parameters):
        total = person("tanf_gross_earned_income", period)
        # 55 Pa. Code 183.22 counts profit. Assume the owner works in
        # the business so the earned income deductions are available.
        profit = max_(
            0,
            total_or_parts(
                person,
                period,
                "partnership_s_corp_income",
                ["partnership_income", "s_corp_income"],
            ),
        )
        year = period.this_year
        age = person("age", year)
        child = person("is_child", year)
        home, couple = person.spm_unit, person.marital_unit
        # An adult child's link or a count that could refer to an adult
        # does not establish parenthood of a child in the case.
        named = linked_child_count(person, year, child) > 0
        youngest_adult = home.min(where(child, np.inf, age))
        counted = (person("own_children_in_household", year) > 0) & (
            youngest_adult > age - PARENT_AGE_GAP
        )
        # Infer a parent from a return only if the child has no parent
        # at home on record and no other adult could be the parent.
        first, second = co_resident_parent_indices(person, year)
        both_away = (person("parent_1_id", year) != 0) & (
            person("parent_2_id", year) != 0
        )
        unnamed = child & (first < 0) & (second < 0) & ~both_away
        youngest = home.min(where(child, age, np.inf))
        possible = ~child & (age >= youngest + PARENT_AGE_GAP)
        alone = couple.any(possible) & (home.sum(possible) == couple.sum(possible))
        claims = couple.any(person.tax_unit.any(unnamed))
        in_case = ~child & where(
            home.any(child),
            couple.any(named | counted) | (claims & alone),
            home.nb_persons() == couple.nb_persons(),
        )
        # 55 Pa. Code 183.22 includes operating a farm. A loss cannot
        # reduce wages or profit from another business.
        farm = where(in_case, max_(0, person("farm_operations_income", period)), 0)
        entered = reported(person, "tanf_gross_earned_income", period)
        # 55 Pa. Code § 183.81(1) excludes a pupil's earnings. Use reported
        # attendance so the default school assumption alone changes no grant.
        school = person("is_in_secondary_school", year) | (
            reported(person, "is_in_k12_school", year)
            & person("is_in_k12_school", year)
        )
        pupil = child & where(
            reported(person, "is_full_time_student", year),
            person("is_full_time_student", year),
            school,
        )
        return where(pupil, 0, total + where(entered, 0, profit + farm))
