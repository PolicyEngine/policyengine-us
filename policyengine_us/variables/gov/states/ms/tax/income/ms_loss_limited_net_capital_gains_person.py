from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
    person_schedule_d_gains,
)


class ms_loss_limited_net_capital_gains_person(Variable):
    value_type = float
    entity = Person
    label = "Mississippi loss-limited capital gains (person)"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Each head's or spouse's share of the capital gain or loss on Form "
        "80-105 line 40: the person's own capital gains and losses plus "
        "capital gain distributions, with a net loss of the head and spouse "
        "limited to Mississippi's own amount and allocated in proportion. A "
        "tax unit dependent's gains and losses are on the dependent's own "
        "return. This matches filer_loss_limited_net_capital_gains_person "
        "while the federal and Mississippi limits are equal; a reform of the "
        "federal limit does not change it."
    )
    reference = "https://www.dor.ms.gov/sites/default/files/tax-forms/individual/80100251%202.pdf#page=10"
    defined_for = StateCode.MS

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.tax.income.capital_loss
        tax_unit = person.tax_unit
        limit = p.limit[tax_unit("filing_status", period)]
        limited_gains = max_(-limit, filer_schedule_d_lines(tax_unit, period).line_16)
        head_or_spouse = ~person("is_tax_unit_dependent", period)
        own_gains = head_or_spouse * (
            person_schedule_d_gains(person, period)
            + max_(0, person("non_sch_d_capital_gains", period))
        )
        filer_gains = tax_unit.sum(own_gains)
        proportion = np.divide(
            own_gains,
            filer_gains,
            out=np.zeros_like(own_gains),
            where=filer_gains != 0,
        )
        # With a net gain each filer keeps their own amount; with a net loss
        # the limited loss is shared in proportion to each filer's own.
        return where(filer_gains < 0, limited_gains * proportion, own_gains)
