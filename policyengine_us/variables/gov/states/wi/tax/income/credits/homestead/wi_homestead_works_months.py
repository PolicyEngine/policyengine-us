from policyengine_us.model_api import *


class wi_homestead_works_months(Variable):
    value_type = int
    entity = TaxUnit
    label = "Months with Wisconsin Works payments for the homestead credit"
    documentation = (
        "Count each month with any Wisconsin Works payment for a community "
        "service job, transitional placement, newborn child or at-risk pregnancy. "
        "To include months with county relief of $400 or more, enter the total "
        "number of distinct months with either kind of payment here."
    )
    definition_period = YEAR
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/viii/54",
        "https://www.revenue.wi.gov/TaxForms2022/2022-ScheduleH.pdf#page=4",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleH-Inst.pdf#page=8",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        unit = person.spm_unit
        claimant = (
            person("is_tax_unit_head_or_spouse", period)
            & person("wi_works_group_member", period)
            & ~person("wi_works_dependent_child", period)
            & (unit("tanf", period) > 0)
        )
        # Infer participation only if all possible claimants file together.
        one_return = unit.sum(claimant) == person.tax_unit.sum(claimant)
        months = np.zeros(tax_unit.count, dtype=int)
        for month in period.get_subperiods(MONTH):
            placed = claimant & person("wi_works_in_employment_position", month)
            participant = where(unit.any(placed), placed, claimant & one_return)
            months += tax_unit.any(participant & (unit("wi_works", month) > 0))
        return months
