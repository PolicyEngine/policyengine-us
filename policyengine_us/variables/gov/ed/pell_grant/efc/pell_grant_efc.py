from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant.dependent.pell_grant_dependent_contribution import (
    dependent_contribution_components,
)


def _round_half_up(amount):
    return np.floor(amount + 0.5)


def _is_supplied(person, name, period):
    simulation = person.simulation
    holder = simulation.get_holder(name)
    return period in holder.get_input_periods(simulation.branch_name)


def _calculate_efc(person, period, parameters, *, round_components=False):
    head_contribution = person("pell_grant_head_contribution", period)
    dependent_contribution = person("pell_grant_dependent_contribution", period)
    head_income = person.tax_unit("pell_grant_primary_income", period)
    formula = person("pell_grant_formula", period).decode_to_str()
    zero_efc_max = parameters(period).gov.ed.pell_grant.efc.automatic_zero
    automatic_zero = head_income <= zero_efc_max

    if round_components:
        # The 2022–2023 EFC Formula Guide (pp. 7 and 10) rounds the parent
        # contribution and each of the student's contributions before adding.
        head_contribution = _round_half_up(head_contribution)
        if _is_supplied(person, "pell_grant_dependent_contribution", period):
            dependent_contribution = _round_half_up(dependent_contribution)
        else:
            income, assets = dependent_contribution_components(
                person, period, parameters
            )
            dependent_contribution = _round_half_up(income) + _round_half_up(assets)

    return select(
        [formula == "A", formula == "B", formula == "C"],
        [
            where(
                automatic_zero,
                0,
                max_(0, head_contribution + dependent_contribution),
            ),
            max_(0, head_contribution),
            where(automatic_zero, 0, max_(0, head_contribution)),
        ],
    )


def efc_for_eligibility(person, period, parameters, efc):
    if _is_supplied(person, "pell_grant_efc", period):
        return _round_half_up(efc)
    return _calculate_efc(person, period, parameters, round_components=True)


class pell_grant_efc(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant expected family contribution"
    definition_period = YEAR

    def formula(person, period, parameters):
        return _calculate_efc(person, period, parameters)
