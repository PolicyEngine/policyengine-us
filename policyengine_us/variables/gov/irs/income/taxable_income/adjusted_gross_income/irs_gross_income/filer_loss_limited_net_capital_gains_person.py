from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    person_schedule_d_gains,
)


class filer_loss_limited_net_capital_gains_person(Variable):
    value_type = float
    entity = Person
    label = "Filer's loss-limited capital gains (person)"
    unit = USD
    definition_period = YEAR
    documentation = (
        "A sole filer receives the return's loss-limited net capital gain or "
        "loss. Joint filers use their own gains, losses and distributions. "
        "When both the return and their combined components show a net loss, "
        "each spouse gets a proportional share of the return's loss, scaling "
        "positive and negative shares by the same factor. A dependent has "
        "no share of the filers' gains or losses."
    )
    reference = "https://www.irs.gov/pub/irs-prior/f1040sd--2025.pdf#page=2"

    def formula(person, period, parameters):
        head_or_spouse = ~person("is_tax_unit_dependent", period)
        own_gains = head_or_spouse * (
            person_schedule_d_gains(person, period)
            + max_(0, person("non_sch_d_capital_gains", period))
        )
        tax_unit = person.tax_unit
        filer_gains = tax_unit.sum(own_gains)
        filer_limited = tax_unit("filer_loss_limited_net_capital_gains", period)
        proportion = np.divide(
            own_gains,
            filer_gains,
            out=np.zeros_like(own_gains),
            where=filer_gains != 0,
        )
        joint_share = where(
            (filer_gains < 0) & (filer_limited < 0),
            filer_limited * proportion,
            own_gains,
        )
        sole_filer = tax_unit.sum(head_or_spouse) == 1
        return where(sole_filer, head_or_spouse * filer_limited, joint_share)
