from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
    person_schedule_d_gains,
)


class az_long_term_capital_gains_subtraction(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    label = "Arizona long-term capital gains subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/43/01022.htm",
        # PDF pages 13, 32
        "https://azdor.gov/sites/default/files/document/FORMS_INDIVIDUAL_2025_140i.pdf#page=13",
        "https://azdor.gov/sites/default/files/2023-03/FORMS_INDIVIDUAL_2022_140i.pdf#page=31",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.az.tax.income.subtractions.capital_gains

        # A.R.S. 43-1022(22) subtracts part of the net long-term capital gain
        # included in federal AGI. The Form 140 worksheet takes the long-term
        # gain alone: "Do not include any short-term capital gains or (losses)
        # in this worksheet". A tax unit dependent's gains are on the
        # dependent's own return. With an overall loss on the filers' return,
        # no gain is in federal AGI.
        # Capital gain distributions reported without Schedule D stay out.
        # The inputs do not record when the fund acquired its assets.
        person = tax_unit.members
        federal = on_federal_return(person, period)
        # Federal aggregation can include other related nondependents.
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        # A sibling's explicit false can fill a missing head flag with false.
        # Keep the federal filer when only one possible head remains.
        missing = ~person.tax_unit.any(head)
        if missing.any():
            candidate = (
                federal & ~spouse & ~reported(person, "is_tax_unit_head", period)
            )
            head = head | (missing & candidate & (person.tax_unit.sum(candidate) == 1))
        marital_unit = person.marital_unit.reference_entity.members_entity_id
        with_head = marital_unit == person.tax_unit.max(where(head, marital_unit, -1))
        filer = federal & (
            head
            | (spouse & (with_head | person("is_related_to_head_or_spouse", period)))
        )
        long_term_capital_gains = tax_unit.sum(
            filer * person("long_term_capital_gains", period).astype(np.float64)
        )
        # A.R.S. 43-1022(22) requires acquisition after December 31, 2011.
        # The 2025 Form 140 instructions (p. 32) treat unknown dates as older,
        # and their worksheet nets the gains and losses of the whole return.
        older = tax_unit.sum(
            filer
            * person(
                "long_term_capital_gains_on_assets_acquired_before_2012", period
            ).astype(np.float64)
        )
        # A net loss on older assets doesn't raise the subtraction.
        long_term_capital_gains = long_term_capital_gains - max_(0, older)
        # Apply the same scope to the federal net-gain test, including line 13.
        other_gains = person_schedule_d_gains(person, period) + max_(
            0, person("non_sch_d_capital_gains", period)
        )
        federal_net_gain = filer_schedule_d_lines(
            tax_unit, period
        ).line_16 - tax_unit.sum((federal & ~filer) * other_gains)
        ltcg_in_agi = where(federal_net_gain > 0, max_(0, long_term_capital_gains), 0)

        return ltcg_in_agi * p.rate
