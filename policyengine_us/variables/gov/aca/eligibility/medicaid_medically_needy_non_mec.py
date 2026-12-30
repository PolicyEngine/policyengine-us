from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.child_buy_in._child_award import (
    award_in_effect,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.medicaid_medically_needy_coverage_months import (
    abd_budget,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_coverage import (
    family_coverage,
)


class medicaid_medically_needy_non_mec(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Medically needy Medicaid excluded from ACA minimum essential coverage"
    documentation = (
        "Medically needy coverage requiring spenddown does not "
        "establish minimum essential coverage (MEC). In comprehensive "
        "states one directly eligible month is treated as MEC for the "
        "annual calculation. Alternative coverage is tested separately."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/26/1.5000A-2#b_2_v",
        "https://www.law.cornell.edu/uscode/text/42/1396a#cc",
        # Iowa MKSN, 441 IAC 75.6(7), PDF pages 16-17.
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://www.medicaid.gov/medicaid/eligibility-policy/minimum-essential-coverage",
        # PDF pages 1-9
        "https://www.medicaid.gov/medicaid/benefits/downloads/state-mec-designations.pdf#page=1",
    )

    def formula(person, period, parameters):
        state = person.household("state_code_str", period)
        category = person("medicaid_category", period)
        selected = category == category.possible_values.MEDICALLY_NEEDY
        if not selected.any():
            return False
        # The medically needy exception in 26 CFR 1.5000A-2(b)(2)(v)
        # does not extend to concurrent Family Opportunity Act Medicaid.
        # Follow the annual convention above: one confirmed MEC month suffices.
        child = selected & person("is_child_disability_buy_in_for_medicaid", period)
        for month in period.get_subperiods(MONTH):
            if not child.any() and not has_input_for_period(
                person.simulation, "medicaid_category_monthly", month
            ):
                continue
            current = person("medicaid_category_monthly", month)
            group = current.possible_values
            full = current == group.CHILD_DISABILITY_BUY_IN
            # A spenddown month can also be covered by a protected award.
            overlap = child & (current == group.MEDICALLY_NEEDY)
            if overlap.any():
                full |= (
                    overlap
                    & award_in_effect(person, month)
                    & person("medicaid_child_buy_in_active", month)
                )
            if full.any():
                selected &= ~(
                    full & person("medicaid_covered_in_month_if_enrolled", month)
                )
                if not selected.any():
                    return False
        limited = selected & np.isin(state, ["FL", "IA", "LA", "NJ", "VA"])
        if not (selected & ~limited).any():
            return limited
        # A spenddown month fails the federal MEC test even in states
        # with a comprehensive benefit package. Use the initial budget
        # for pregnancy continuations. Either direct route can establish MEC.
        months, direct = family_coverage(person, period, parameters)
        abd, direct_abd = abd_budget(person, period, parameters)
        spenddown_only = ((months > 0) | abd) & ~(direct | direct_abd)
        return limited | (selected & spenddown_only)
