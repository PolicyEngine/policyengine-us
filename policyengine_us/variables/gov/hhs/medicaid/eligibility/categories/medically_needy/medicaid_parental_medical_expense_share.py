from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.deemed.from_ineligible_parent._medicaid_parental_deeming import (
    medicaid_parental_deeming_children,
    medicaid_parental_deeming_parents,
    va_deeming_parent_rows,
    va_parent_total,
)


class medicaid_parental_medical_expense_share(Variable):
    value_type = float
    entity = Person
    label = "Medicaid child's share of parents' medical expenses"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.121#p-435.121(f)(1)(iii)",
        "https://www.ecfr.gov/current/title-42/section-435.831#p-435.831(d)",
        "https://www.ecfr.gov/current/title-20/section-416.1165",
        "https://www.dmas.virginia.gov/media/mghpujpo/m05-1-1-26.pdf#page=56",
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0805-000-00/0805-020-00/0805-020-15/",
    )

    def formula(person, period, parameters):
        # Split the financially responsible parents' expenses among the
        # children so each expense is deducted once. Virginia M0530.001(D)
        # and Missouri MHABD 0805.020.15 follow the state's deeming rules.
        tax_unit = person.tax_unit
        state = person.household("state_code_str", period)
        eligible_child = medicaid_parental_deeming_children(person, period, state)
        responsible_parent = medicaid_parental_deeming_parents(
            person, period, parameters, state, eligible_child
        )
        expenses = person("medicaid_medically_needy_medical_expenses", period)
        virginia = state == "VA"
        va_children = virginia & eligible_child
        parental_expenses = tax_unit.sum(expenses * responsible_parent)
        eligible_children = tax_unit.sum(eligible_child & ~virginia)
        share = parental_expenses / max_(eligible_children, 1)
        if np.any(va_children):
            rows = va_deeming_parent_rows(
                person, period, responsible_parent, va_children
            )
            # Count each parent's own children so half-siblings cannot
            # deduct the same medical bill twice (M0530.001 D).
            siblings = np.bincount(rows[rows >= 0], minlength=person.count)
            parent_share = expenses / max_(siblings, 1)
            share = where(va_children, va_parent_total(rows, parent_share), share)
        return where(eligible_child, share, 0)
