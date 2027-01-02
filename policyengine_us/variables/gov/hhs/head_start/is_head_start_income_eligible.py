from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.head_start.head_start_gross_income import (
    head_start_family_income,
)
from policyengine_us.variables.gov.hhs.head_start.head_start_housing_cost import (
    PERSON_HOUSING_COSTS,
)
from policyengine_us.variables.gov.hhs.head_start.is_outside_head_start_family import (
    head_start_person_income,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class is_head_start_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Early Head Start or Head Start income eligible"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-45/section-1302.12",
        "https://www.hhs.gov/answers/programs-for-families-and-children/how-can-i-get-my-child-into-head-start/index.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.head_start.income_limit
        spm_unit = person.spm_unit
        countable_income = spm_unit("head_start_countable_income", period)
        guideline = spm_unit("spm_unit_fpg", period)
        if period.start.year >= 2021:
            outside_mask = person("is_outside_head_start_family", period)
            outside = spm_unit.sum(outside_mask)
            income = head_start_person_income(person, period, parameters)
            # Compare at stored precision so rounding cannot mimic an entry.
            entered = spm_unit(
                "head_start_gross_income", period
            ) != head_start_family_income(spm_unit, period, parameters).astype(
                np.float32
            )
            size = spm_unit.sum(~outside_mask)
            state_group = person.household("state_group_str", period)
            full_guideline = guideline
            guideline = where(
                (outside > 0) & ~entered,
                fpg(size, state_group, period, parameters),
                guideline,
            )
            housing = parameters(period).gov.hhs.head_start.housing_cost_adjustment
            applies = spm_unit("head_start_applies_housing_cost_adjustment", period)
            full_gross = where(
                entered,
                spm_unit("head_start_gross_income", period),
                spm_unit.sum(income),
            )
            full_cost = add(spm_unit, period, housing.housing_cost_sources)
            elder = spm_unit.any(
                outside_mask & (linked_child_count(person, period) > 0)
            )
            unassigned = add(
                spm_unit,
                period,
                [
                    source
                    for source in housing.housing_cost_sources
                    if source not in PERSON_HOUSING_COSTS
                    and source != "mortgage_payments"
                ],
            )
            if "mortgage_payments" in housing.housing_cost_sources:
                unassigned = unassigned + max_(
                    spm_unit("mortgage_payments", period)
                    - spm_unit.sum(person("home_mortgage_interest", period)),
                    0,
                )
            full_income = full_gross - where(
                applies,
                max_(full_cost - housing.income_share_threshold * full_gross, 0),
                0,
            )
            # Keep the full test if neither return nor marriage links a
            # pregnant applicant to a known parent or child.
            first, second = co_resident_parent_indices(person, period)
            parent = linked_child_count(person, period, person("age", period) < 18) > 0
            linked = parent | (first >= 0) | (second >= 0)
            unplaced = (
                person("is_pregnant", period)
                & ~outside_mask
                & (outside > 0)
                & ~person.tax_unit.any(linked)
                & ~person.marital_unit.any(linked)
            )
            # A pregnant applicant outside the children's family applies
            # with her tax unit and any separately filing resident spouse.
            applicant = outside_mask & person("is_pregnant", period)
            if applicant.any():
                tax_unit = person.tax_unit
                marital_unit = person.marital_unit
                spm_id = spm_unit.reference_entity.members_entity_id
                tax_id = tax_unit.reference_entity.members_entity_id
                separate_spouse = (
                    (marital_unit.sum(person.filled_array(1)) == 2)
                    & (marital_unit.sum(spm_id) == 2 * spm_id)
                    & (marital_unit.sum(tax_id) != 2 * tax_id)
                )

                def family_sum(values):
                    spouse = marital_unit.sum(values) - values
                    return tax_unit.sum(values) + where(separate_spouse, spouse, 0)

                own_income = family_sum(income)
                own_size = tax_unit.sum(person.filled_array(1)) + separate_spouse
                own_cost = family_sum(
                    add(
                        person,
                        period,
                        [
                            source
                            for source in housing.housing_cost_sources
                            if source in PERSON_HOUSING_COSTS
                        ],
                    )
                )
                if "mortgage_payments" in housing.housing_cost_sources:
                    own_cost += min_(
                        spm_unit("mortgage_payments", period),
                        family_sum(person("home_mortgage_interest", period)),
                    )
                excess = max_(own_cost - housing.income_share_threshold * own_income, 0)
                own_income = own_income - where(applies, excess, 0)
                countable_income = where(applicant, own_income, countable_income)
                guideline = where(
                    applicant, fpg(own_size, state_group, period, parameters), guideline
                )
            countable_income = where(unplaced, full_income, countable_income)
            guideline = where(unplaced, full_guideline, guideline)
        # Income "equal to or below" the poverty line meets the statutory
        # limit (45 CFR 1302.12(c)(1)(i)); a program may also enroll families
        # whose income is "below" 130% of the poverty line (45 CFR 1302.12(d)),
        # so the discretionary limit is a strict bound.
        uses_discretionary_limit = spm_unit(
            "head_start_uses_discretionary_income_limit", period
        )
        under_statutory_limit = countable_income <= guideline * p.statutory
        under_discretionary_limit = countable_income < guideline * p.discretionary
        result = where(
            uses_discretionary_limit,
            under_discretionary_limit,
            under_statutory_limit,
        )
        if period.start.year < 2021:
            return result
        # Preserve a qualifying full-unit test when the payer is unknown.
        full_eligible = where(
            uses_discretionary_limit,
            full_income < full_guideline * p.discretionary,
            full_income <= full_guideline * p.statutory,
        )
        return result | (
            applies
            & (unassigned > 0.005)
            & ((elder & ~outside_mask) | applicant)
            & full_eligible
        )
